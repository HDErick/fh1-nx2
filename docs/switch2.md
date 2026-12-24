# The Switch 2 build

This fork adds a native Nintendo Switch 2 build of FH1-nx, and builds it on Windows without WSL. It is a modified
version, not an FH1-nx release: don't report its problems to the FH1-nx project.

Based on FH1-nx (https://github.com/KazekiKitten/fh1-nx), licensed under the GNU GPL v3.

> [!WARNING]
> It runs on a console, but little of the game has been played on it. What has been checked, and what has not, is in
> [State](#state).

## What differs from the Switch 1 build

| | Switch 1 | Switch 2 |
| --- | --- | --- |
| Toolchain | devkitA64, libnx | devkitA64 with libounce, `-mcpu=cortex-a78c+crypto`, `__SWITCH2__` |
| GPU API | deko3d | drako3d (deko3d's API for the Ampere GPU), through `tools/switch2/include/deko3d.h` |
| Shader compiler on the console | uam (Maxwell) | uam2rt (Mesa's GLSL front end and NAK, Ampere), `src/renderer/fh1_dk_uam2.cpp` |
| Shader cache files | `shadercache_dksh.bin` | `shadercache_dksh_sw2.bin`: the machine code of one GPU is nothing to the other |
| Guest memory | the 360's mirrored windows are mappings of the same memory | one copy; the mirrored addresses are folded onto it |
| Write watches | page faults | none: display lists are checked by their content hash (`gpu_d3d_list_watch = 2`) |
| Processor cores | 3 for the game, or 4 with the forwarder; the last one shared with the system | 6 (0 to 5), none shared; the main thread runs on 0, 2 and 3 (`switch_guest_priority_entries`), core 1 is the GPU recorder's |
| Output | 720p or 1080p | 1080p, upscaled from the game's 720p with FSR 1 (`fh1_upscale`) |
| Frame rate | 30, 60 or no cap (a 60 Hz screen) | the same, and up to 120 with a variable refresh rate on the console's screen |
| Resolution of the game | 1280x720, dynamic down to 960x540 | 1280x720; dynamic resolution and the game's motion blur are off by default |
| Other defaults | in `app/fh1_switch_defaults.toml` | 60 FPS, SMAA, reflections every 2nd frame, the reduced AI car, AI physics and race detail (`app/fh1_switch2_defaults.toml`) |

**Guest memory.** Homebrew on the Switch 2 can't map the same memory twice, nor resume after a CPU fault. The Xbox 360's
physical memory is visible at 0xA0000000, 0xC0000000 and 0xE0000000 (the last one 4 KB ahead); here only the first
exists, and every access computes its address: from 0xC0000000 on, minus 0x20000000; from 0xE0000000 on, minus
0x40000000 plus 0x1000. The generated code does it in the SDK's address macros, the hand-written functions in
`fh1_nativo_comun.h` and `src/renderer/fh1_mem_invitado.h`. A hand-written function that adds a guest address to the
base by itself is a bug on the Switch 2 for any address above 0xC0000000.

**Shaders.** NAK takes the same GLSL as uam but for `dk_h2op`, a built-in of uam: `src/renderer/fh1_dk_uam2_glsl.h` has it
in GLSL. One difference remains: uam's products give 0 for 0 times anything, as the Xbox 360's do, and NAK's follow IEEE
(0 times infinity is NaN). Black or flashing pixels in one material would be that.

**Over 60 FPS.** `fh1_limite_fps` "120" and "unlimited" follow the screen (`HzDePantalla`, `fh1_dk_nucleo.cpp`): the
swapchain asks for 120 Hz and a variable refresh rate, and the system decides. FH1 makes one frame every two guest vblanks,
so the vblanks run at 240 Hz then. Two things held the game at 60 before, whatever the cap: the vblanks, always at 120 Hz,
and the SDK presenter's own limiter (`host_present_fps_limit`), which now paces the settings menu's repaints only. The log
says the screen's rate, and whether VRR is on, at each change (`the screen runs at`).

**Upscaling.** The output pass paints a 1920x1080 image from the game's 1280x720 one, HUD included, so `fh1_upscale` (the
menu's UPSCALING row) always acts; the default is `fsr_full`. On the Switch 1 it only acts under dynamic resolution. EASU
has a second form of its arithmetic for this GPU (`EN_F32` in `fh1_dk_destinos.cpp`): plain floats, not `dk_h2op`'s halves.

Between frames the game waits until its render thread is nearly done if that one runs late
(`PinyonShiftWaitForRenderSync`). Late is measured against 60 FPS for every cap from 60 up. Against 120, which no race
reaches, it waited in every frame, and heavy races fell from 54 to 40 FPS (console logs, 2026-12-23).

**The SDK.** `patches/shiftglue-sdk-switch2.patch` is for the public
[shiftglue-sdk](https://github.com/KazekiKitten/shiftglue-sdk) at the commit named in `tools/switch2/build.py`: the
Switch 2 platform code, and the address folding in the headers that compute host addresses themselves
(`rex/ppc/byte_loops.h`, `rex/ppc/vec_unaligned_loads.h`).

## What you need

- Windows 10 or 11, Git for Windows, Python 3.11 or newer with `pip install unicorn xxhash`
- Visual Studio 2022 Build Tools with the C++ workload (its CMake and Ninja are used) and LLVM 20 for Windows: they build
  the code generator
- MSYS2's ucrt64 `g++` with zstd: it builds the shader lister
- devkitPro with devkitA64, the `switch-dev` packages, zlib and zstd for the Switch, and **libounce** in `libounce/`
- [drako3d](https://github.com/ouncebrew/drako3d): its headers and `libdrako3d.a`
- uam2rt: `include/uam2rt.h` and `lib/libuam2rt.a` (Mesa's compiler as a library for the Switch 2)
- your own copy of the game, extracted (see [building.md](building.md)), and the shader package made from it
  (`deko3d_glsl.bin`, `fh1_shaders.nfsspv`)
- about 30 GB of disk, and 16 GB of memory for `--jobs 4`

The game's files, the generated code, the shaders and the NRO are made from your copy of the game: none of them is in the
repository, and none may be added to it.

## Building

Give the paths as options or as `FH1_SW2_*` variables (`python tools/switch2/build.py --help`):

```powershell
$env:FH1_SW2_SDK = "D:/fh1/sdk"                     # cloned by the first step
$env:FH1_SW2_GAME = "D:/fh1/game_root"
$env:FH1_SW2_SHADERS = "D:/fh1/shaders"
$env:FH1_SW2_UAM2RT = "D:/fh1/uam2rt"
$env:FH1_SW2_DRAKO3D_INCLUDE = "D:/fh1/drako3d/include"
$env:FH1_SW2_DRAKO3D_LIBRARY = "D:/fh1/drako3d/lib/libdrako3d.a"
$env:FH1_SW2_LLVM = "D:/fh1/llvm-20/bin"
python tools/switch2/build.py all
```

The steps can be run one at a time: `sdk`, `generator`, `codegen`, `shaders`, `configure`, `build`, `package`. The `shaders`
step runs the Switch 2's own compiler library on the PC, in the Unicorn emulator, so the console finds the ordinary
variants compiled. It stops and resumes where it was. The variants specialised with values from the game's draws are
compiled by the console the first time each is drawn, and kept.

`python tools/switch2/tests/run_ppc_forms_test.py --sdk <SDK>` compares the SDK's exact forms of the PowerPC
instructions with the ones the code generator writes, on the emulated CPU, and checks the address folding in them.

## Installing

Copy `out/switch2/sdmc/switch/fh1-nx2` to `sdmc:/switch/`, and your extracted game to its `game_root/`. Start the homebrew
menu with full memory (hold R while a game starts) and run `fh1-nx2.nro`: the program needs far more than the album's
share. (Older packages called it `fh1nx.nro`; delete that one.) The folder is the
program's own: settings (`fh1nx.toml`), logs (`logs/fh1nx_NNN.log`) and caches are written in it.

## State

Checked on the PC:

- the whole program compiles and links for the Switch 2 (`tools/switch2/check_binary.py` on the result: no undefined
  symbols, no system call the console refuses, no read of the timer register that faults there);
- all 10,116 ordinary shader variants compile with the console's compiler, and the renderer's own loader reads the cache
  they are in (`tools/switch2/tests/check_shader_cache.cpp`);
- the output pass's shaders, which the console compiles itself, compile too
  (`tools/switch2/tests/check_output_shaders.py`);
- the SDK's instruction forms give the results of the ones they replace, on an emulated CPU
  (`tools/switch2/tests/run_ppc_forms_test.py`).

On a console (2026-12-22): it starts, plays and draws. The first run had a black picture: the renderer asked newlib's heap
(`sbrk`, `mallinfo`) for room before making an image, and on the Switch 2 malloc is libounce's, which those say nothing
of. On 2026-12-23 the console's screen ran at 120 Hz with a variable refresh rate and the menus at 120 FPS; races ran
between 40 and 56, with 14 to 15 ms of GPU work a frame. Not looked at closely yet: glitches and long sessions. The
newest `logs/fh1nx_NNN.log` has the frame times and any error.

Not in this build: frame generation (its shaders are Maxwell's), the tiled cache (its sizes were measured for Maxwell),
the Switch 1's clock and SaltyNX handling, and link-time and profile-guided optimisation (`-D FH1_LTO=ON` is there, not
tried).

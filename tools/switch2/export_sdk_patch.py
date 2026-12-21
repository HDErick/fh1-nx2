#!/usr/bin/env python3
"""Writes patches/shiftglue-sdk-switch2.patch from an SDK checkout: its changes against the commit build.py names, new files
included. The submodules (materialize_symlinks.py changes files in them) are left out.

    python tools/switch2/export_sdk_patch.py <SDK checkout>
"""
import os
import pathlib
import subprocess
import sys
import tempfile

from build import SDK_COMMIT, SDK_PATCH

sdk = pathlib.Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as folder:
    # A copy of the index, so the checkout's own is not touched.
    env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(folder) / 'index'))

    def git(*command):
        return subprocess.run(['git', '-C', str(sdk), '-c', 'core.autocrlf=false', '-c', 'core.safecrlf=false', *command],
                              check=True, env=env, capture_output=True).stdout

    git('read-tree', SDK_COMMIT)
    git('add', '-A', '--', 'CMakeLists.txt', 'cmake', 'include', 'resources', 'src', 'thirdparty/CMakeLists.txt',
        'thirdparty/ffmpeg-overlay')
    patch = git('diff', '--cached', '--binary', '--ignore-submodules=all', SDK_COMMIT)
SDK_PATCH.parent.mkdir(exist_ok=True)
SDK_PATCH.write_bytes(patch)
print(f'{SDK_PATCH}: {len(patch):,} bytes, {patch.count(b"diff --git ")} files')

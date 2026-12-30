"""Verify the build toolchain with a small, self-contained draft compile."""

import os
from pathlib import Path
import shutil
import sys
import tempfile

from . import Map, pipeline, wad

OUTPUT = pipeline.ROOT/"out"


def run(qbsp_dir=None, lighting_dir=None):
    fixes = set()
    for name, directory, option in (("qbsp", qbsp_dir, "--qbsp-dir"),
                                    ("vis", lighting_dir, "--lighting-dir"),
                                    ("light", lighting_dir, "--lighting-dir")):
        try:
            tool = pipeline.resolve_tool(directory or pipeline.DEFAULT_TOOLS, name)
        except ValueError:
            reason = f"Expected exactly one copy in {directory or pipeline.DEFAULT_TOOLS}"
        except OSError as error:
            reason = str(error)
        else:
            if os.access(tool, os.X_OK):
                print(f"OK   {name}  {tool}", flush=True)
                continue
            reason = f"Not executable: {tool}"
        print(f"FAIL {name}  {reason}", file=sys.stderr)
        if directory:
            fixes.add(f"Check the directory supplied to {option}.")
        else:
            fixes.add("Install the default tools with: python3 tools/bootstrap.py --toolchain plus")
    if fixes:
        for fix in sorted(fixes):
            print(fix, file=sys.stderr)
        return 1

    OUTPUT.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="doctor-", dir=OUTPUT))
    try:
        textures = wad.make_blockout(root/"blockout.wad")
        room = Map("Toolchain check", _minlight="16")
        room.room("room", (-256, -256, 0), (256, 256, 256))
        room.entity("info_player_start", (0, 0, 24))
        room.light((64, 64, 160), 300)
        source = room.write(root/"room.map", [textures])
        pipeline.build(source, root, "draft", qbsp_dir=qbsp_dir, lighting_dir=lighting_dir)
    except (ValueError, OSError, KeyError) as error:
        print(f"FAIL draft build: {error}\nCheck the files in {root}", file=sys.stderr)
        return 1
    shutil.rmtree(root)
    print("PASS Draft room compiled and validated. Next: python3 examples/atrium.py")
    return 0

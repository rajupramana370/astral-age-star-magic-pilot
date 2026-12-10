#!/usr/bin/env python3
"""Hand in the keyframe sheet of the Astral Age pilot video.

The sandbox entry point: copies keyframes.jpg (the 8-still sheet made from
video.mp4 with the competition's exact ffmpeg commands) to
/output/entry.png and prints that path. Standard library only.
"""
import os
import shutil
import sys


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    sheet = os.path.join(here, "keyframes.jpg")
    if not os.path.isfile(sheet):
        raise SystemExit(f"missing keyframe sheet: {sheet}")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, "entry.png")
        shutil.copyfile(sheet, out)
    except OSError:
        out_dir = os.path.join(here, "output")
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, "entry.png")
        shutil.copyfile(sheet, out)
    if os.path.getsize(out) != os.path.getsize(sheet):
        raise SystemExit("copied sheet does not match keyframes.jpg")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

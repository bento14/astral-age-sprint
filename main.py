#!/usr/bin/env python3
"""Astral Age Sprint entrypoint (make.fun program/v1).

Copies this repository's keyframes.jpg (the 8-still sheet of video.mp4)
to /output/entry.png and prints that path. Standard library only.
"""
import os
import shutil

out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
shutil.copyfile(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "keyframes.jpg"),
    out,
)
print(out)

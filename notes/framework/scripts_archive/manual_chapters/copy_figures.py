"""Copies pictures from a take's folder into the manual's figures and checks each copy byte for byte, printing its size
and the first characters of its SHA-1; first typed inline for Chapter 9's six pictures of the RC network.

Usage: python copy_figures.py <take folder> <figures folder> <name.png> [...]
"""
import hashlib
import shutil
import sys
from pathlib import Path

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
for name in sys.argv[3:]:
    shutil.copyfile(src / name, dst / name)
    a, b = (src / name).read_bytes(), (dst / name).read_bytes()
    print(name, len(b), "same" if a == b else "DIFFERENT", hashlib.sha1(b).hexdigest()[:10])

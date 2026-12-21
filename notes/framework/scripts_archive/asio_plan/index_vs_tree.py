"""One-off: the entries of a (damaged) index file, version 2, against a commit's tree: what would be staged.

Usage: python index_vs_tree.py <repo> <index file> <rev>
"""
import struct
import subprocess
import sys

repo, index_path, rev = sys.argv[1:4]
data = open(index_path, "rb").read()
assert data[:4] == b"DIRC"
ver, n = struct.unpack(">II", data[4:12])
assert ver == 2, ver
entries = {}
pos = 12
for _ in range(n):
    mode = struct.unpack(">I", data[pos + 24:pos + 28])[0]
    sha = data[pos + 40:pos + 60].hex()
    flags = struct.unpack(">H", data[pos + 60:pos + 62])[0]
    end = data.index(b"\x00", pos + 62)
    path = data[pos + 62:end].decode("utf-8")
    entries[(path, (flags >> 12) & 3)] = (f"{mode:o}", sha)
    pos += (end - pos + 1 + 7) // 8 * 8
print(f"{len(entries)} entries parsed; entries end at byte {pos} of {len(data)}")

out = subprocess.run(["git", "-C", repo, "ls-tree", "-r", "-z", rev], capture_output=True, check=True).stdout
tree = {}
for rec in out.split(b"\x00"):
    if rec:
        meta, path = rec.split(b"\t", 1)
        mode, _, sha = meta.decode().split()
        tree[path.decode("utf-8")] = (mode, sha)
print(f"{len(tree)} paths in {rev}'s tree")

stages = [k for k in entries if k[1] != 0]
differ = [p for (p, s) in entries if s == 0 and p in tree and entries[(p, 0)] != tree[p]]
extra = [p for (p, s) in entries if s == 0 and p not in tree]
missing = [p for p in tree if (p, 0) not in entries]
print(f"unmerged entries: {stages}")
print(f"entries differing from the tree (staged changes): {differ}")
print(f"entries not in the tree (staged additions): {extra}")
print(f"tree paths not in the index (staged deletions): {missing}")

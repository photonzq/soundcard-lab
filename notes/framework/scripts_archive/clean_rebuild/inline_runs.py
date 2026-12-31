"""The three short Python runs made inline (python -c) during the clean rebuild of plan Section 38.13, kept as they ran:

  presets  the configure and build presets whose name holds "package", read from CMakePresets.json at a commit, to see
           the build folder (binaryDir) and the cache variables that clean_package_windows.ps1 builds with;
  folders  a package zip's files counted by their top folder (bin, examples, licenses, web) or as files at the top,
           which compare_package_zips.py now prints with its summary;
  working  whether the working plan and the scripts' index hold HEAD's text (line endings aside), before
           record_section38_13.py wrote its section; run from the repository's root.

Usage: inline_runs.py presets <repository root> <commit>
       inline_runs.py folders <package zip>
       inline_runs.py working
"""
import collections
import json
import subprocess
import sys
import zipfile


def presets(root, commit):
    text = subprocess.run(["git", "-C", root, "show", f"{commit}:CMakePresets.json"], capture_output=True,
                          check=True).stdout
    d = json.loads(text)
    for k in ("configurePresets", "buildPresets"):
        for p in d.get(k, []):
            if "package" in p["name"] or p["name"] in ("windows-base", "base"):
                print(k, json.dumps(p, indent=1))
    print("version", d.get("version"), "cmakeMinimumRequired", d.get("cmakeMinimumRequired"))


def folders(path):
    z = zipfile.ZipFile(path)
    c = collections.Counter()
    for n in z.namelist():
        p = n.split("/")
        if n.endswith("/"):
            continue
        c[p[1] if len(p) > 2 else "(top) " + p[1]] += 1
    for k, v in sorted(c.items()):
        print(v, k)


def working():
    for p in ("notes/framework/framework_plan.md", "notes/framework/scripts_archive/README.md"):
        head = subprocess.run(["git", "--no-optional-locks", "show", "HEAD:" + p], capture_output=True).stdout
        head = head.decode("utf-8")
        work = open(p, "rb").read().decode("utf-8").replace("\r\n", "\n")
        print(p, "working == HEAD:", work == head, len(work), len(head))


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("presets", "folders", "working"):
        sys.exit(__doc__)
    if sys.argv[1] == "presets":
        presets(*sys.argv[2:4])
    elif sys.argv[1] == "folders":
        folders(sys.argv[2])
    else:
        working()

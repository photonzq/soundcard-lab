"""Committed the zoom window's route /zoom (plan Sections 99.17 and 99.18, commit 07cef767) through a temporary index:
HEAD's tree plus these files, each blob hashed from bytes Python read (git on a Drive checkout can read stale
content), then update-ref with the old HEAD as guard. Prints the new commit. Run from the repository's root."""
import os
import subprocess
import sys
import tempfile

REPO = os.getcwd()
FILES = [
    "frontend/checks/lockin_units_check.js",
    "frontend/checks/page_logic_check.js",
    "frontend/checks/zoomspectrum_page_check.js",
    "frontend/checks/zoom_route_live_check.py",
    "frontend/web/app.js",
    "frontend/web/index.html",
    "frontend/web/lockin.html",
    "frontend/web/lockin.js",
    "frontend/web/zoomspectrum.js",
    "gateway/src/zoom.cpp",
    "notes/framework/framework_plan.md",
    "notes/framework/interfaces.md",
    "notes/framework/scripts_archive/README.md",
    "notes/framework/scripts_archive/zoom/zoom_route_plan.py",
    "notes/framework/scripts_archive/zoom/zoom_route_build.py",
    "notes/framework/scripts_archive/zoom/zoom_route_interfaces.py",
    "notes/framework/scripts_archive/zoom/zoom_route_as_built.py",
]
MSG = """Zoom spectrum window at a route of its own, /zoom, opened by links (plan Sections 99.17 and 99.18)

The window takes nothing from another page, so the gateway now serves zoomspectrum.html at /zoom (zoom.cpp registers
the route in zoom_init; the same ETag and no-cache as the other pages); /static/zoomspectrum.html stays served. It is
not among the header's links. The main page's Zoom and the Lock-in page's Zoom spectrum are links to /zoom and
/zoom?demod=J (the address following the demodulator selected); a plain left click opens the window of 1200 by 820
pixels named scm-zoom as before, as the user chose, and a click with a modifier key, a middle click, a copied address
or a bookmark use the link as a link. The window keys its folded plots by its address and copies once the values kept
under the old address where /zoom has none. The X-Y and 3D waterfall windows stay fed by the main page.

Checks: zoom_route_live_check.py (new, 10 of 10 on Windows), zoomspectrum_page_check.js 112, page_logic_check.js 833,
lockin_units_check.js 398, header_check.js and replies_check.js pass; the gateway builds without warnings with MSVC at
level 4 and gcc -Wall -Wextra, and zoom_check passes 113 of 113 on Linux. interfaces.md Sections 8, 40, 40.5 and 40.6.
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], cwd=REPO, env=env, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout.decode().strip()


def main():
    head = git("rev-parse", "HEAD")
    if git("symbolic-ref", "HEAD") != "refs/heads/main":
        sys.exit("not on main")
    fd, idx = tempfile.mkstemp(prefix="zr-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f in FILES:
        data = open(os.path.join(REPO, f), "rb").read()
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        blob = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data)
        git("update-index", "--add", "--cacheinfo", f"100644,{blob},{f}", env=env)
    tree = git("write-tree", env=env)
    commit = git("commit-tree", tree, "-p", head, "-F", "-", inp=MSG.encode())
    git("update-ref", "-m", "commit: zoom route", "refs/heads/main", commit, head)
    os.remove(idx)
    print(head[:8], "->", commit[:8])
    print(git("diff", "--stat", head, commit))


if __name__ == "__main__":
    main()

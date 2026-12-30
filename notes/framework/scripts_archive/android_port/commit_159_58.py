"""Plan Section 159.58 (the console's icons and the title bar's icon blank: the resource table kept the manifest's own
package), committed on main through a temporary index: build_apk.sh made from HEAD's blob by edit_resources_package.py,
the section below inserted at the end of Section 159 in HEAD's plan (refused unless 159.57 is the last subsection),
the scripts whole, their README rows after commit_159_57_p1.py's row; main moved with the old HEAD as guard; each
working file written only where it equalled HEAD's blob; the index entries reset.

    python commit_159_58.py MESSAGE_FILE        (from the repository's root)
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/android_port"
OWN = [f"{HERE}/edit_resources_package.py", f"{HERE}/commit_159_58.py"]
SCRIPT = "android/build_apk.sh"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
ANCHOR_PREFIX = "| `android_port/commit_159_57_p1.py` |"
ROWS = ("| `android_port/edit_resources_package.py` | Section 159.58: `build_apk.sh` renames the resource table's "
        "package to the application id as well (`--rename-resources-package`). Takes a root folder. | Historical |\n"
        "| `android_port/commit_159_58.py` | Section 159.58 with the build change, committed on main through a "
        "temporary index. | Historical |\n")
SECTION = """
### 159.58 The console's Expand and Collapse icons drawn blank: the resource table kept the manifest's own package, so the lookup by name found nothing

**What it looked like.** The user saw that the console's Expand icon, and its Collapse icon once expanded, are not
drawn on the phone, while a tap in their place still expands or collapses the console. The title bar's app icon
(`showTitleIcon`) is missing for the same reason, silently.

**Why.** The build makes no `R` class, so `MainActivity` takes both icons by name:
`getResources().getIdentifier(on ? "ic_console_collapse" : "ic_console_expand", "drawable", getPackageName())`, and
`getIdentifier("ic_launcher", "mipmap", getPackageName())` for the title bar. `getPackageName()` is the application id,
`org.soundcardlab`, which `build_apk.sh` gives the APK with `aapt2 link --rename-manifest-package`. That option
"Renames the package in AndroidManifest.xml" (`aapt2 link --help`, build tools 36.0.0) and nothing else: the resource
table keeps the manifest's own package, `scm.app`. `aapt2 dump resources` of the newest APK on the Linux test computer
(`soundcardlab-2014-c84f14e2-trial-trimmed.apk`) shows "Package name=scm.app id=7f" beside the application id
`org.soundcardlab` from `aapt2 dump packagename`. Android's resource lookup by name compares the package named in the
request with each loaded table's own package name (`AssetManager2::GetResourceId`, frameworks/base/libs/androidfw), so
`org.soundcardlab:drawable/ic_console_expand` matches no table and `getIdentifier` returns 0. `setExpanded` sets an
image only for a non-zero id, so the button keeps no image: blank, with its touch target and its listener intact. The
manifest's own references (`@mipmap/ic_launcher` for the launcher, `@drawable/...` inside the adaptive icon) are
resource ids, not names, which is why the launcher icon shows.

**The fix.** `build_apk.sh` also passes `--rename-resources-package "$app_id"` ("Renames the package in resources
table"), so the table's package is the application id that `getPackageName()` returns, and every lookup by name in
the app's own package finds its resource, now and for any later one. The resources keep their ids (the manifest's icon
reference is 0x7f020000, `ic_launcher`, before and after), the manifest's class names stay `scm.app.*`, and the Java namespace and the
intents' action strings (`scm.app.action.START`, `STOP`) are untouched. Checked by linking the app's resources and
manifest with build tools 36.0.0 both ways on the Linux test computer: with the manifest's option alone the table is
`scm.app`, with both it is `org.soundcardlab`, the icon's id and the activity's class name the same in both. No APK
was built and nothing was run on the phone.

**If it recurs.** A blank icon with a working tap points to a lookup by name that returned 0; `aapt2 dump resources`
of the APK shows the table's package on its first line ("Package name=..."), which must equal the application id of
`aapt2 dump packagename`, as must the package any `getIdentifier` call names.
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def norm(b):
    return b.replace(b"\r\n", b"\n")


head = git("rev-parse", "HEAD").decode().strip()
blobs = {f: norm(Path(f).read_bytes()) for f in OWN}
if any(b"\0" in d for d in blobs.values()):
    sys.exit("NUL bytes in a file: a stale read")
base = {f: git("show", f"{head}:{f}") for f in (SCRIPT, PLAN, README)}
tmp = Path(tempfile.mkdtemp(prefix="scm-159-58-"))
try:
    (tmp / SCRIPT).parent.mkdir(parents=True)
    (tmp / SCRIPT).write_bytes(base[SCRIPT])
    r = subprocess.run([sys.executable, f"{HERE}/edit_resources_package.py", str(tmp)], capture_output=True)
    if r.returncode:
        sys.exit(r.stderr.decode(errors="replace") + r.stdout.decode(errors="replace"))
    blobs[SCRIPT] = norm((tmp / SCRIPT).read_bytes())
finally:
    shutil.rmtree(tmp, ignore_errors=True)
plan = base[PLAN].decode("utf-8")
cut = plan.index("\n## 160. ")
last = plan.rfind("\n### 159.", 0, cut)
if not plan.startswith("\n### 159.57 ", last) or "### 159.58 " in plan:
    sys.exit("159.57 is not the last subsection of Section 159, or a 159.58 is there already")
blobs[PLAN] = (plan[:cut].rstrip("\n") + "\n" + SECTION + plan[cut:]).encode("utf-8")
readme = base[README].decode("utf-8")
at = readme.find(ANCHOR_PREFIX)
if at < 0 or readme.count(ANCHOR_PREFIX) != 1 or "`android_port/commit_159_58.py`" in readme:
    sys.exit("README: the anchor row is not there once, or the rows are there already")
end = readme.index("\n", at) + 1
blobs[README] = (readme[:end] + ROWS + readme[end:]).encode("utf-8")

fd, idx = tempfile.mkstemp(prefix="scm-index-")
os.close(fd)
os.remove(idx)
env = dict(os.environ, GIT_INDEX_FILE=idx)
git("read-tree", head, env=env)
for f, data in blobs.items():
    mode = (git("ls-tree", head, "--", f).decode().split() or ["100644"])[0]
    sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
    git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
tree = git("write-tree", env=env).decode().strip()
c = git("commit-tree", tree, "-p", head, "-F", sys.argv[1]).decode().strip()
os.remove(idx)
if set(git("diff", "--name-only", head, c).decode().split()) != set(blobs):
    sys.exit("the commit's paths differ from the files meant")
git("update-ref", "-m", "commit: plan 159.58", "refs/heads/main", c, head)
for f, old in base.items():
    w = Path(f).read_bytes()
    if norm(w) == norm(old):
        t = Path(f + ".tmp-159-58")
        t.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in w else blobs[f])
        os.replace(t, f)
    elif norm(w) != blobs[f]:
        print(f"{f}: the working file held other edits: left as it is, the change is in the commit only")
lock = Path(".git/index.lock")
if lock.exists() and lock.stat().st_size == 0:
    lock.unlink()
subprocess.run(["git", "reset", "-q", "--", *blobs], capture_output=True)
bad = [f for f in blobs if git("cat-file", "blob", f"{c}:{f}") != blobs[f]]
disk = [f for f in blobs if norm(Path(f).read_bytes()) != blobs[f]]
print("main ->", c[:8], "| blobs:", "as meant" if not bad else bad, "| working files:",
      "as committed" if not disk else disk)

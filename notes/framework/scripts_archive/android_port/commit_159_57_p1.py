"""Plan 159.57's case P1 as the user chose it, committed on main through a temporary index: MainActivity.java made from
HEAD's blob by edit_mic_refusal_message.py, the paragraph below added at the end of 159.57 in HEAD's plan (refused
unless 159.57 is the last subsection before Section 160), the two scripts whole, their README rows after
commit_159_57.py's row; main moved with the old HEAD as guard; each working file written only where it equalled HEAD's
blob; the index entries reset.

    python commit_159_57_p1.py MESSAGE_FILE        (from the repository's root)
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/android_port"
OWN = [f"{HERE}/edit_mic_refusal_message.py", f"{HERE}/commit_159_57_p1.py"]
JAVA = "android/src/scm/app/MainActivity.java"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
ANCHOR_PREFIX = "| `android_port/commit_159_57.py` |"
ROWS = ("| `android_port/edit_mic_refusal_message.py` | Section 159.57, case P1: the console line after a refused "
        "microphone true whether or not Android asked, naming Android's settings for the app. Takes a root folder. | "
        "Historical |\n"
        "| `android_port/commit_159_57_p1.py` | P1 committed on main through a temporary index, with 159.57's paragraph "
        "on the user's choice and these rows. | Historical |\n")
PARAGRAPH = """
**The user chose P1, as built.** `onRequestPermissionsResult` now says, after a refused microphone: "The engine needs
the microphone. Press Start to be asked again; if Android shows no question (it stops asking after two refusals), allow
the microphone in Android's settings for this app: Apps, Soundcard Lab Engine, Permissions, Microphone." The app's
name in it is the manifest's label. Nothing else changed: a refusal still starts nothing, and a grant still goes on to
`startPrograms`. The app's Java compiles against API 36's `android.jar` as `build_apk.sh` compiles it, with no new
warning; no APK was built and nothing was run on the phone.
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
base = {f: git("show", f"{head}:{f}") for f in (JAVA, PLAN, README)}

tmp = Path(tempfile.mkdtemp(prefix="scm-159-57-"))
try:
    (tmp / JAVA).parent.mkdir(parents=True)
    (tmp / JAVA).write_bytes(base[JAVA])
    r = subprocess.run([sys.executable, f"{HERE}/edit_mic_refusal_message.py", str(tmp)], capture_output=True)
    if r.returncode:
        sys.exit(r.stderr.decode(errors="replace") + r.stdout.decode(errors="replace"))
    blobs[JAVA] = norm((tmp / JAVA).read_bytes())
finally:
    shutil.rmtree(tmp, ignore_errors=True)

plan = base[PLAN].decode("utf-8")
cut = plan.index("\n## 160. ")
last = plan.rfind("\n### 159.", 0, cut)
if not plan.startswith("\n### 159.57 ", last) or "**The user chose P1, as built.**" in plan:
    sys.exit("159.57 is not the last subsection of Section 159, or the paragraph is there already")
blobs[PLAN] = (plan[:cut].rstrip("\n") + "\n" + PARAGRAPH + plan[cut:]).encode("utf-8")
readme = base[README].decode("utf-8")
at = readme.find(ANCHOR_PREFIX)
if at < 0 or readme.count(ANCHOR_PREFIX) != 1 or "`android_port/commit_159_57_p1.py`" in readme:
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
git("update-ref", "-m", "commit: plan 159.57 P1", "refs/heads/main", c, head)
for f, old in base.items():
    w = Path(f).read_bytes()
    if norm(w) == norm(old):
        t = Path(f + ".tmp-159-57")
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

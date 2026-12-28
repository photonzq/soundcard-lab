"""Commits the fixes of plan Section 159.55 one by one on android-port: HEAD's files are copied to a temporary folder,
each edit script is run there in order, and after each step the files of one fix go into a private index and a commit
whose parent is the previous one. The ref moves only if it still names the start. At the end every changed file must
equal the worktree's (after line-ending normalisation), else nothing is moved.
Usage: python commit_review_fixes.py <worktree> <scripts folder> <scratch folder>"""
import os, subprocess, sys, tempfile, shutil
from pathlib import Path

wt, scripts, scratch = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
def git(*a, env=None, inp=None):
    r = subprocess.run(["git", *a], cwd=wt, capture_output=True, env=env, input=inp)
    if r.returncode != 0: sys.exit(f"git {' '.join(a)} failed: {r.stderr.decode()}")
    return r.stdout.decode().strip()

FILES = ["android/jni/scm_bridge.cpp", "android/src/scm/app/Bridge.java", "android/src/scm/app/RecorderService.java",
         "android/src/scm/app/ProgramService.java", "android/src/scm/app/GatewayService.java",
         "android/src/scm/app/EngineService.java", "android/src/scm/app/AppFiles.java",
         "android/src/scm/app/SystemReports.java", "android/src/scm/app/MainActivity.java", "android/AndroidManifest.xml"]
STEPS = [  # (script to run first or None, files to commit, message)
    ("edit_recorder_args.py", ["android/jni/scm_bridge.cpp", "android/src/scm/app/Bridge.java",
                               "android/src/scm/app/RecorderService.java"],
     "Android app: the recorder's arguments stay in the bridge as the bytes the gateway sent, so that none passes through a Java string, whose JNI conversions take modified UTF-8 (a folder's name holding a character beyond the Basic Multilingual Plane reached the recorder changed, or aborted it under CheckJNI), and the recorder's socket reads a connection's request with a 3 s timeout, so that a connection that sends nothing cannot keep the recorder from the next recording (plan Section 159.55, claims 1a and 1b)"),
    ("edit_stop_race.py", ["android/src/scm/app/ProgramService.java", "android/src/scm/app/GatewayService.java",
                           "android/src/scm/app/EngineService.java"],
     "Android app: a Stop during a program's start is no longer lost: no program is started once a stop was asked, and the stop function is called again every 100 ms until the program has returned, for at most 30 s, since Bridge.stop finds none before the library is loaded and the gateway clears its quit flag in gw_init; a Stop that finds no engine in its process ends a gateway that its state shows running alone (plan Section 159.55, claim 2)"),
    ("edit_state_atomic.py", ["android/src/scm/app/AppFiles.java", "android/src/scm/app/ProgramService.java",
                              "android/src/scm/app/RecorderService.java"],
     "Android app: a program's state file is replaced in one step, written beside it and renamed over it, so that the services' waits at Stop and the main screen never read it empty while it is rewritten (plan Section 159.55, claim 6)"),
    ("edit_nsd_rates.py", ["android/src/scm/app/GatewayService.java"],
     "Android app: the announcement's name is volatile, since NsdManager's callbacks write it on their own thread, and a failed registration forgets its listener on the main thread, so that the next withdrawal does not unregister a listener NsdManager has dropped and write a false error to the console (plan Section 159.55, claim 7)"),
    (None, ["android/src/scm/app/SystemReports.java"],
     "Android app: a device's rate field is empty, any rate, where one of its PCM profiles lists no rate, as Android means an empty list, whatever its other profiles list (plan Section 159.55)"),
    ("edit_notifications.py", ["android/AndroidManifest.xml", "android/src/scm/app/MainActivity.java"],
     "Android app: the app declares POST_NOTIFICATIONS and, on Android 13 and later, the first Start asks for it with the microphone, once only, so that the engine's foreground notification shows in the notification drawer; Start depends on the microphone alone (plan Section 159.55, claim 5a)"),
]

start = git("rev-parse", "HEAD")
tmp = Path(tempfile.mkdtemp(dir=scratch))
for f in FILES:
    (tmp / f).parent.mkdir(parents=True, exist_ok=True)
    (tmp / f).write_bytes(subprocess.run(["git", "show", f"{start}:{f}"], cwd=wt, capture_output=True, check=True).stdout)
parent = start
commits = []
for script, files, msg in STEPS:
    if script:
        r = subprocess.run([sys.executable, str(scripts / script)], cwd=tmp, capture_output=True, text=True)
        if r.returncode != 0: sys.exit(f"{script} failed: {r.stdout}{r.stderr}")
    env = dict(os.environ, GIT_INDEX_FILE=str(scratch / "git" / "idx_review"))
    if os.path.exists(env["GIT_INDEX_FILE"]): os.remove(env["GIT_INDEX_FILE"])
    git("read-tree", parent, env=env)
    for f in files:
        mode = git("ls-tree", parent, f).split()[0]
        blob = git("hash-object", "-w", "--path", f, str(tmp / f), env=env)
        git("update-index", "--cacheinfo", f"{mode},{blob},{f}", env=env)
    changed = git("diff-index", "--cached", "--name-only", parent, env=env).split()
    if sorted(changed) != sorted(files): sys.exit(f"step changed {changed}, expected {files}")
    tree = git("write-tree", env=env)
    msgfile = scratch / "git" / "msg_review.txt"
    msgfile.write_text(msg + "\n", encoding="utf-8")
    parent = git("commit-tree", tree, "-p", parent, "-F", str(msgfile))
    commits.append(parent)
# the result must equal the worktree's files, blob for blob
for f in FILES:
    final = git("rev-parse", f"{parent}:{f}")
    mine = git("hash-object", "--path", f, str(wt / f))
    if final != mine: sys.exit(f"{f}: the commits' result differs from the worktree's file; nothing moved")
git("update-ref", "refs/heads/android-port", parent, start)
print("start", start)
for c in commits: print("commit", c)
shutil.rmtree(tmp)

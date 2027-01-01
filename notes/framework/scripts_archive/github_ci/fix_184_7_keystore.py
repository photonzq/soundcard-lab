"""Plan 184.7's step 2 corrected (framework_plan.md and its text in section184_7.md beside this script): the keystore
that signs the installed app lies on the Linux test computer in the home folder the Android builds ran with,
~/scm-work/android-port/app-home, not in ~/.android, which holds only adb's keys there. Its certificate's SHA-256,
03:75:6B:...:C6:C3, is that of the signer of the APK of build 2045 (apksigner verify --print-certs), read on
1 January 2027. With --commit and a message file, the plan's and the section file's new texts are committed on main
through a temporary index with this script and its row in the scripts' index; the plan's text is HEAD's with this
one replacement, never the working file; the working files are written after, and the shared index's entries set
last, waiting for its lock.

Usage:  python fix_184_7_keystore.py <repository root> [--check | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
SECTION = "notes/framework/scripts_archive/github_ci/section184_7.md"
ME = "notes/framework/scripts_archive/github_ci/fix_184_7_keystore.py"
INDEX = "notes/framework/scripts_archive/README.md"
ROW_AFTER = "| `github_ci/record_184_7.py` |"
ROW = ("| `github_ci/fix_184_7_keystore.py` | Plan 184.7's step 2 corrected: the keystore lies in the home folder "
       "the Android builds ran with on the Linux test computer, its fingerprint that of the APK of build 2045; "
       "committed with this row. Arguments: the repository's root, `--check` or `--commit` and the message file. "
       "| Historical |")
OLD = ("2. For an APK, add the secret `ANDROID_KEYSTORE_B64`: the keystore that signs the installed app (on the Linux "
       "test\n   computer, `~/.android/debug.keystore`), base64-encoded on one line, under the repository's Settings, "
       "Secrets and\n   variables, Actions.")
NEW = ("2. For an APK, add the secret `ANDROID_KEYSTORE_B64`: the keystore that signs the installed app, "
       "base64-encoded on one\n   line, under the repository's Settings, Secrets and variables, Actions. On the Linux "
       "test computer the Android\n   builds ran with the home folder `~/scm-work/android-port/app-home`, so the "
       "keystore is\n"
       "   `~/scm-work/android-port/app-home/.android/debug.keystore` (`~/.android` holds only adb's keys there); its\n"
       "   certificate's SHA-256, 03:75:6B:D4:...:2B:C6:C3, is that of the APK of build 2045.")


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def fixed(text, path):
    if text.count(OLD) != 1:
        raise SystemExit(f"{path}: the old text is not there exactly once")
    if any(len(line) > 120 for line in NEW.split("\n")):
        raise SystemExit("the new text has a line over 120 characters")
    return text.replace(OLD, NEW)


def main():
    root = Path(sys.argv[1]).resolve()
    plan_old = git(root, "show", f"HEAD:{PLAN}").decode("utf-8")
    plan_new = fixed(plan_old, PLAN)
    sec = (root / SECTION).read_bytes().decode("utf-8").replace("\r\n", "\n")
    sec_new = sec if NEW in sec else fixed(sec, SECTION)
    index_old = git(root, "show", f"HEAD:{INDEX}").decode("utf-8")
    lines = index_old.split("\n")
    at = [i for i, line in enumerate(lines) if line.startswith(ROW_AFTER)]
    if len(at) != 1 or ROW in lines:
        raise SystemExit("the index has no single row to follow, or holds this row already")
    index_new = "\n".join(lines[:at[0] + 1] + [ROW] + lines[at[0] + 1:])
    if "--commit" not in sys.argv[2:]:
        print(f"{PLAN}: HEAD's text with the replacement, {plan_new.count(chr(10)) - plan_old.count(chr(10))} lines "
              f"added; {SECTION}: {'holds it already' if NEW in sec else 'to be replaced'}")
        return
    message = Path(sys.argv[sys.argv.index("--commit") + 1]).read_bytes()
    head = git(root, "rev-parse", "HEAD").decode().strip()
    contents = {PLAN: plan_new.encode("utf-8"), SECTION: sec_new.encode("utf-8"),
                INDEX: index_new.encode("utf-8"),
                ME: (root / ME).read_bytes().replace(b"\r\n", b"\n")}
    blobs = {p: git(root, "hash-object", "-w", "--stdin", data=d).decode().strip() for p, d in contents.items()}
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git(root, "read-tree", head, env=env)
        for p, b in blobs.items():
            git(root, "update-index", "--add", "--cacheinfo", f"100644,{b},{p}", env=env)
        tree = git(root, "write-tree", env=env).decode().strip()
    new = git(root, "commit-tree", tree, "-p", head, "-F", "-", data=message).decode().strip()
    git(root, "update-ref", "refs/heads/main", new, head)
    for p, d in contents.items():
        print(f"{p}: {'committed as written' if git(root, 'show', f'{new}:{p}') == d else 'DIFFERS in the commit'}")
    pairs = ((PLAN, plan_new, plan_old), (SECTION, sec_new, sec), (INDEX, index_new, index_old))
    for p, text, old in pairs:
        target = root / p
        raw = target.read_bytes()
        crlf = b"\r\n" in raw
        now = raw.decode("utf-8").replace("\r\n", "\n")
        if now == text:
            print(f"{p} (working file): holds the result already")
        elif now == old or (p != INDEX and OLD in now):
            result = text if now == old else now.replace(OLD, NEW)
            target.write_bytes((result.replace("\n", "\r\n") if crlf else result).encode("utf-8"))
            print(f"{p} (working file): written")
        else:
            print(f"{p} (working file): LEFT ALONE")
    print(f"main {head[:8]} -> {new[:8]}")
    for p, b in blobs.items():
        for _ in range(60):
            done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "update-index", "--add",
                                   "--cacheinfo", f"100644,{b},{p}"], capture_output=True)
            if done.returncode == 0:
                break
            if b"index.lock" not in done.stderr:
                raise SystemExit(done.stderr.decode("utf-8", "replace"))
            time.sleep(1.0)
        else:
            print(f"the index stayed locked at {p}; set it later with git reset -q -- {p}")
            return
    print("the shared index's entries are the commit's blobs")


if __name__ == "__main__":
    main()

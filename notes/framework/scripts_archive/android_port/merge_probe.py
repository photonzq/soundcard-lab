"""What a merge of android-port into main would conflict on, and what it would break, without touching any checkout
(framework_plan.md, Section 159.48): the commits and files on each side since the fork point, git's trial merge
(merge-tree --write-tree, which writes only objects), and the checks a trial merge cannot make: command codes defined
twice, the plan's numbering (plan_numbers_check.py on the merged tree), headings defined twice in the plan and in
interfaces.md, reference labels defined twice, the index's table rows that occur twice (against those already twice at
the fork point), and the calls that main's side added to the code the Android build compiles that bionic lacks or the
app seccomp filter blocks. Given a scratch folder, it also runs every Node page check on the merged pages (the
frontend and engine/src, which one check reads, exported into the folder).

    python -X utf8 merge_probe.py <repository root> [<scratch folder>]

It reads the local branches main and android-port.
"""
import collections
import io
import os
import re
import subprocess
import sys
import tarfile

ROOT = sys.argv[1]
SCRATCH = sys.argv[2] if len(sys.argv) > 2 else None
MAIN, BRANCH = "main", "android-port"
PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"
README = "notes/framework/scripts_archive/README.md"
# bionic: shm_open and shm_unlink are missing (NDK r30, bits/posix_limits.h: _POSIX_SHARED_MEMORY_OBJECTS is
# __BIONIC_POSIX_FEATURE_MISSING), pthread_cancel is not implemented, sem_open fails; the rest are the system calls of
# bionic's SECCOMP_BLOCKLIST_APP.TXT under their libc names (klogctl is the syslog system call; bionic's syslog() is the
# logging function and passes)
ANDROID_BAD = ["shm_open", "shm_unlink", "pthread_cancel", "sem_open", "setuid", "setgid", "setreuid", "setregid",
               "setresuid", "setresgid", "setgroups", "setfsuid", "setfsgid", "chroot", "mount", "umount2", "adjtimex",
               "clock_adjtime", "clock_settime", "settimeofday", "acct", "klogctl", "swapon", "swapoff",
               "sethostname", "setdomainname", "reboot", "init_module", "finit_module", "delete_module"]


def git(*args, check=True):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, capture_output=True)
    if check and r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r


def text(rev, path):
    return git("show", f"{rev}:{path}").stdout.decode("utf-8", errors="replace")


def twice(items):
    return sorted(k for k, n in collections.Counter(items).items() if n > 1)


def main():
    base = git("merge-base", MAIN, BRANCH).stdout.decode().strip()
    ahead = {r: git("rev-list", "--count", f"{base}..{r}").stdout.decode().strip() for r in (MAIN, BRANCH)}
    files = {r: set(git("diff", "--name-only", base, r).stdout.decode().split()) for r in (MAIN, BRANCH)}
    print(f"fork point {base[:8]}; main {ahead[MAIN]} commits ahead, android-port {ahead[BRANCH]}")
    print(f"files changed: main {len(files[MAIN])}, android-port {len(files[BRANCH])}, "
          f"both {len(files[MAIN] & files[BRANCH])}")

    r = git("merge-tree", "--write-tree", "--name-only", "--messages", MAIN, BRANCH, check=False)
    out = r.stdout.decode(errors="replace").split("\n")
    tree = out[0].strip()
    blank = out.index("") if "" in out else len(out)
    conflicted = [line for line in out[1:blank] if line]
    messages = [line for line in out[blank + 1:] if line.startswith("CONFLICT")]
    print(f"\ntrial merge: tree {tree[:8]}, {len(conflicted)} file(s) in conflict")
    for line in messages:
        print("  " + line)

    codes = re.findall(r"(CMD_[A-Z0-9_]+)\s*=\s*(\d+)", text(tree, "engine/src/command_ring.h"))
    print("\ncommand codes defined twice:", twice(v for _, v in codes) or "none")

    plan = text(tree, PLAN)
    print("plan headings defined twice:", twice(re.findall(r"(?m)^#{2,4} (\d+(?:\.\d+)*) ", plan)) or "none")
    print("plan reference labels defined twice:", twice(re.findall(r"(?m)^- \[([A-Z]+\d+)\]", plan)) or "none")
    print("interfaces.md headings defined twice:",
          twice(re.findall(r"(?m)^#{2,4} (\d+(?:\.\d+)*) ", text(tree, IFACE))) or "none")
    rows_now = set(twice(line for line in text(tree, README).split("\n") if line.startswith("| `")))
    rows_then = set(twice(line for line in text(base, README).split("\n") if line.startswith("| `")))
    print(f"index rows twice: {len(rows_now)}, of which new since the fork point: {len(rows_now - rows_then)}")
    for row in sorted(rows_now - rows_then):
        print("  " + row[:150])

    added = [line[1:] for line in git("diff", base, MAIN, "--", "engine", "gateway", "recorder").stdout.decode(
        "utf-8", errors="replace").split("\n") if line.startswith("+") and not line.startswith("+++")]
    calls = collections.Counter(m for line in added for m in re.findall(r"\b(" + "|".join(ANDROID_BAD) + r")\s*\(",
                                                                          line))
    print("\ncalls main's side added that bionic lacks or the app filter blocks:", dict(calls) or "none")

    check = os.path.join(ROOT, "notes/framework/scripts_archive/figure_alt_text/plan_numbers_check.py")
    nums = subprocess.run([sys.executable, "-X", "utf8", check, ROOT, tree, "159"], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    print("\nplan_numbers_check on the merged tree:")
    for line in nums.stdout.strip().split("\n")[-4:]:
        print("  " + line)

    if SCRATCH:
        dest = os.path.join(SCRATCH, "merged")
        data = git("archive", "--format=tar", tree, "frontend", "engine/src").stdout
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            tar.extractall(dest, filter="data")
        checks = sorted(f for f in os.listdir(os.path.join(dest, "frontend", "checks")) if f.endswith(".js"))
        failed = []
        for c in checks:
            rc = subprocess.run(["node", os.path.join("frontend", "checks", c)], cwd=dest, capture_output=True,
                                timeout=300).returncode
            if rc != 0:
                failed.append(f"{c} ({rc})")
        print(f"\nNode page checks on the merged pages: {len(checks) - len(failed)} of {len(checks)} pass"
              + (f"; failed: {', '.join(failed)}" if failed else ""))


if __name__ == "__main__":
    main()

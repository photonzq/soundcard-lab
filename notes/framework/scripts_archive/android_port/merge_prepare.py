"""Builds the merge of android-port into main without moving any branch or touching any checkout (framework_plan.md,
Section 159.48): git's merge of the two tips (merge-tree --write-tree, which writes only objects), the three conflicts
resolved as Section 159.48 proposes, each found exactly as expected or nothing is made, and the merge commit, with
main's tip as its first parent and android-port's as its second, made through a private index. On top of it goes the
commit of the user's choice L2, no instance lock on Android: under __ANDROID__ the three lock functions of
platform_posix.cpp answer without a lock, and the diagnostics leave check_instance_lock out. Prints both commits and
writes them, with the two tips, to merge_prepared.txt in the scratch folder.

    python merge_prepare.py <repository root> <scratch folder>
"""
import os
import re
import subprocess
import sys

ROOT, SCRATCH = sys.argv[1], sys.argv[2]
ENGINE_MAIN = "engine/apps/engine_main.cpp"
CHECKS = "engine/diagnostics/platform_checks.cpp"
LICENCES = "packaging/web_licenses.cmake"
POSIX = "engine/src/platform_posix.cpp"
LICENCES_AT = "8a94e2aa"  # the branch's commit whose web_licenses.cmake main's copy equals (blob 43955af3)

HUB_BRANCH = (
    "#if defined(__ANDROID__)\n"
    "    // The hub that hands the shared regions' descriptors to the gateway and the recorder (shm.h; framework_plan.md,\n"
    "    // Section 159.17): started before the engine creates its first region, stopped on every way out of this function.\n"
    "    if (!shm_serve_start(err, sizeof(err))) {\n"
    "        std::printf(\"%s\\n\", err);\n"
    "        return 1;\n"
    "    }\n"
    "    struct HubStop {\n"
    "        ~HubStop() { shm_serve_stop(); }\n"
    "    } hub_stop;\n"
    "#endif\n")
MAIN_THEIRS = (
    "    char err[256];\n"
    "    if (!plat_init(&g_stop, err, sizeof(err))) {\n"
    "        std::printf(\"%s\\n\", err);\n"
    "        return 1;\n"
    "    }\n" + HUB_BRANCH)
FAIL_OLD = "        std::printf(\"%s\\n\", err);\n        return 1;\n"
FAIL_NEW = "        std::printf(\"%s\\n\", err);\n        plat_done();\n        return 1;\n"
CHECKS_OURS = "    check_instance_lock();\n"
CHECKS_THEIRS = "#if defined(__ANDROID__)\n    check_hub();\n#endif\n"

L2_EDITS = {
    POSIX: [
        ("int plat_lock_take(const char* name, char* err, size_t errlen) {\n",
         "#if defined(__ANDROID__)\n"
         "// Android: no instance lock (framework_plan.md, Section 159.48, the user's choice L2). bionic has no shm_open;\n"
         "// Android keeps one instance of the app's engine service, which refuses a second start, and an engine started\n"
         "// from adb's shell stops at the hub, whose name a running engine holds (shm_android.cpp, Section 159.17).\n"
         "int plat_lock_take(const char*, char*, size_t) { return 1; }\n"
         "bool plat_lock_held(const char*) { return false; }\n"
         "bool plat_lock_taken_by(const char*, uint32_t) { return false; }\n"
         "#else\n"
         "int plat_lock_take(const char* name, char* err, size_t errlen) {\n"),
        ("    return n > 0 && std::strtoul(text, nullptr, 10) == pid;\n}\n",
         "    return n > 0 && std::strtoul(text, nullptr, 10) == pid;\n}\n#endif  // __ANDROID__\n"),
    ],
    CHECKS: [
        ("// The instance's lock (framework_plan.md, Section 161, case A), under a name of this run's own: free before "
         "anyone\n",
         "#if !defined(__ANDROID__)  // Android has no instance lock (framework_plan.md, Section 159.48)\n"
         "// The instance's lock (framework_plan.md, Section 161, case A), under a name of this run's own: free before "
         "anyone\n"),
        ("#if !defined(_WIN32)\n    shm_unlink(name);  // the check's own lock file; an engine's stays for the next "
         "engine of its instance\n#endif\n}\n",
         "#if !defined(_WIN32)\n    shm_unlink(name);  // the check's own lock file; an engine's stays for the next "
         "engine of its instance\n#endif\n}\n#endif\n"),
        (CHECKS_OURS + CHECKS_THEIRS,
         "#if defined(__ANDROID__)\n    check_hub();  // and no instance lock to check (Section 159.48)\n#else\n"
         "    check_instance_lock();\n#endif\n"),
    ],
}
MSG_MERGE = (
    "Merge android-port into main (plan Section 159.48): the Android port (plan Sections 159.9 to 159.48) with main's "
    "work since the fork point ff17eec9. The three conflicts resolved as Section 159.48 proposes: engine_main.cpp keeps "
    "main's order (plat_init and the instance's lock ahead of the FFT wisdom, Section 161) and starts the Android hub "
    "after the check for a stop during the wisdom, before the first region, calling plat_done() on its failure; "
    "platform_checks.cpp runs both the lock's check and the hub's; packaging/web_licenses.cmake is the branch's copy, "
    "main's being the branch's state at 8a94e2aa")
MSG_L2 = (
    "Android: no instance lock, the user's choice L2 (plan Section 159.48): bionic has no shm_open, so under "
    "__ANDROID__ plat_lock_take reports the lock taken, plat_lock_held not held and plat_lock_taken_by no process; the "
    "app runs one engine, and one started from adb's shell stops at the hub; the diagnostics leave check_instance_lock "
    "out on Android")
CONFLICT = re.compile(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", re.S)


def git(*args, env=None, ok=(0,)):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode not in ok:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def blob_text(rev, path):
    return git("cat-file", "blob", f"{rev}:{path}").decode("utf-8")


def resolve_one(text, path, ours_want, theirs_want, resolved):
    blocks = CONFLICT.findall(text)
    if len(blocks) != 1 or blocks[0] != (ours_want, theirs_want):
        sys.exit(f"{path}: the conflict is not the one Section 159.48 resolves ({len(blocks)} block(s)); nothing made")
    return CONFLICT.sub(lambda m: resolved, text)


def put(env, path, text, mode):
    r = subprocess.run(["git", "--no-optional-locks", "hash-object", "-w", "--stdin"], cwd=ROOT, env=env,
                       input=text.encode("utf-8"), capture_output=True, check=True)
    blob = r.stdout.decode().strip()
    git("update-index", "--add", "--cacheinfo", f"{mode},{blob},{path}", env=env)


def mode_of(rev, path):
    return git("ls-tree", rev, "--", path).decode().split()[0]


def commit(env, parents, message):
    tree = git("write-tree", env=env).decode().strip()
    args = ["commit-tree", tree]
    for p in parents:
        args += ["-p", p]
    return git(*args, "-m", message, env=env).decode().strip()


def main():
    os.makedirs(SCRATCH, exist_ok=True)
    env = dict(os.environ, GIT_INDEX_FILE=os.path.join(os.path.abspath(SCRATCH), "index_merge"))
    main_tip = git("rev-parse", "main").decode().strip()
    branch_tip = git("rev-parse", "android-port").decode().strip()
    out = git("merge-tree", "--write-tree", "--name-only", "--messages", main_tip, branch_tip, ok=(0, 1)).decode()
    lines = out.split("\n")
    merged = lines[0].strip()
    conflicted = set(lines[1:lines.index("")]) if "" in lines else set()
    if conflicted != {ENGINE_MAIN, CHECKS, LICENCES}:
        sys.exit(f"the conflicts are not the three of Section 159.48: {sorted(conflicted)}; nothing made")
    if git("rev-parse", f"{main_tip}:{LICENCES}") != git("rev-parse", f"{LICENCES_AT}:{LICENCES}"):
        sys.exit(f"main's {LICENCES} is no longer the branch's at {LICENCES_AT}; nothing made")

    hub = HUB_BRANCH.replace(FAIL_OLD, FAIL_NEW)
    if hub.count("plat_done();") != 1:
        sys.exit("the hub's failure path was not found once; nothing made")
    resolved = {
        ENGINE_MAIN: resolve_one(blob_text(merged, ENGINE_MAIN), ENGINE_MAIN, "", MAIN_THEIRS, hub),
        CHECKS: resolve_one(blob_text(merged, CHECKS), CHECKS, CHECKS_OURS, CHECKS_THEIRS, CHECKS_OURS + CHECKS_THEIRS),
        LICENCES: blob_text(branch_tip, LICENCES),
    }
    for path, text in resolved.items():
        if "<<<<<<<" in text or ">>>>>>>" in text:
            sys.exit(f"{path}: conflict markers remain; nothing made")
    git("read-tree", merged, env=env)
    for path, text in resolved.items():
        put(env, path, text, mode_of(merged, path))
    merge = commit(env, [main_tip, branch_tip], MSG_MERGE)

    git("read-tree", merge, env=env)
    for path, edits in L2_EDITS.items():
        text = blob_text(merge, path)
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"{path}: the text to replace occurs {text.count(old)} times, not once: {old[:60]!r}")
            text = text.replace(old, new)
        put(env, path, text, mode_of(merge, path))
    l2 = commit(env, [merge], MSG_L2)

    with open(os.path.join(SCRATCH, "merge_prepared.txt"), "w", encoding="utf-8") as fh:
        fh.write(f"main {main_tip}\nandroid-port {branch_tip}\nmerge {merge}\nl2 {l2}\n")
    print(f"main {main_tip[:8]}, android-port {branch_tip[:8]}: merge commit {merge[:8]}, L2 commit {l2[:8]} "
          f"(no branch moved)")


if __name__ == "__main__":
    main()

"""Plan Section 148.8, several copies on one computer as built, appended after Section 148.7 in the working tree of
the checkout this script lies in (the clone of the build; the subsection reaches main with the branch's merge). The
numbers come from the build's records, as the call gives them.

Run from the repository's root:  python notes/framework/scripts_archive/instances/notes_section148_8.py
                                  (--preview OUT.md writes the subsection alone)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import bullets, wrap  # noqa: E402

H8 = "### 148.8 Several copies as built, and what the checks showed"

S8 = (
    "The design of Sections 148.3 and 148.4 with the user's choices of Section 148.7 was built in a clone of main, "
    "branch `instances`, and merged; Linux's package check waits for the test computer (below)."
)

ITEMS8 = [
    "**The engine** takes `--instance K`, 1 to 100: `engine_dir_name_for` names the directory `<prefix>-engine` for "
    "instance 1 and `<prefix>-engine-K` from 2 on (`engine/src/engine_dir.cpp`), and an engine of instance 2 or more "
    "prints `instance K` before its directory's line.",
    "**The enhancements journal on Windows**, found while building and missing from Table 350: an engine puts back "
    "every value of its journal when it starts and when it stops (`engine/apps/engine_main.cpp`, "
    "`sysfx_restore_all`), so that a second engine with the same journal would switch back on the enhancements that "
    "the first had switched off. Instance K from 2 on keeps `sysfx_journal-K.txt` beside the first's (`engine/src/"
    "wasapi_sysfx.cpp`, `sysfx_default_journal`), as case 3a keeps the logs apart; a crashed instance's journal is put "
    "back at that instance's next start.",
    "**The gateway** takes `--instance K` (`gateway/src/instance.h`): its engine's directory (`engine_link.cpp`) and, "
    "from instance 2 on, `lockin_history/K` and `meters_log/K` (`lockin_disk.cpp`, `meters_log.cpp`). It takes "
    "`--port-tries N`, 16 by default, 1 to 100: `server_start_search` (`server.cpp`) tries the ports from `--port`. "
    "CivetWeb names the system's error number after `cannot bind to ADDRESS: ` (`civetweb.c`, lines 15900 and 15916), "
    "which `server_bind_error` reads; `server_port_taken` counts `EADDRINUSE` on Linux, and `WSAEADDRINUSE` and "
    "`WSAEACCES` on Windows, whose `WSAEACCES` is a port another socket holds exclusively or one in a range the system "
    "keeps for itself. The gateway prints each port passed over and the one taken, and the addresses it prints and its "
    "mDNS announcement name the port taken.",
    "**The launcher** (`launcher/launcher.cpp`) takes `--port-tries` and goes through the instances (`pick_instance`): "
    "the first whose directory names no live engine gets a new engine, a live engine started by hand is used, and one "
    "whose parent process is a running `soundcardlab` sends it on. `started_by_launcher` reads the parent from the "
    "system's process snapshot on Windows, where the parent must also have started before the engine, so that a "
    "process number taken again after a parent ended does not count, and from `/proc/PID/stat` and `/proc/PPID/exe` on "
    "Linux, where an engine whose parent ended belongs to init or a subreaper. The launcher passes "
    "`--instance K` from instance 2 on, finds "
    "the port its own gateway holds over the range (`gateway_port`, with `port_owner.h`), and its Page line names the "
    "instance from 2 on.",
    "**The start scripts** pass `--port-tries 1`: they open the page on the port they asked for without asking which "
    "program holds it. **The Python client** takes the instance: `directory_name(instance)` and "
    "`Engine(client_name, instance=1)` in `frontend/scm_client/engine.py`.",
]

S8B = "The checks, on Windows and on Linux:"

ITEMS8B = [
    "**The programs' checks on Windows** (`build.ps1 -RunChecks` on the branch): {win_checks}. New among them: "
    "`platform_checks` names the instances' directories as the gateway and the Python client write them; "
    "`port_search_check` ({port_checks} checks) reads CivetWeb's reasons, counts this system's numbers, passes over "
    "two ports held by plain listeners to the third, ends with the range named when both ports of two tries are held, "
    "keeps `server_start`'s message for one try, and ends at once on an address this computer does not have; and "
    "`lockin_disk_check` ({lockin_checks}) and `meters_log_check` ({meters_checks}) write two instances into one "
    "data folder: instance 1's segment file is still there after instance 2's first write, and instance 2's lies in "
    "its subfolder. `options_check.py` refuses `--instance` and `--port-tries` outside 1 to 100 for the three "
    "programs ({options_checks} checks).",
    "**The Windows package** 0.1.0-d551dfa, built in a folder of its own "
    "(`scripts_archive/instances/build_package_private.cmd`) without a compiler warning: `package_check_windows.py` "
    "passes all {pkg_checks} checks, with four new runs. With 8961 held by a plain listener the launcher named its "
    "page on 8962; with both ports of `--port-tries 2` held it ended with exit code 1, the range named and no page; a "
    "second copy started while the first ran served instance 2 on 8962, two engines and two gateways ran, each page's "
    "state (`GET /api/v1/state`) named its own engine, and Shut down on the second left the first running; an engine "
    "started by hand was used as instance 1 and left running when the launcher stopped. That last run failed once in "
    "the check itself: the check's process ignored Ctrl+C, which the engine it started inherits, so its Ctrl+C could "
    "not stop the engine; the check now switches Ctrl+C on before it starts the engine, as the launcher does for its "
    "programs.",
    "**Linux**, on the test computer beside the user's own copy of the program, which was in use there "
    "(`scripts_archive/instances/linux_safe_checks.sh`, which starts no engine or gateway on a device): {linux}",
]

S8C = (
    "Not run yet: Linux's package check with its new runs (6 to 9) and a second copy there, since the user's own copy "
    "of the program ran on the Linux test computer, which those runs would have shared. The documents follow "
    "the build: "
    "interfaces.md Sections 3, 8.9 and 27.1, the lock-in history's and the Meters log's folders and the enhancements "
    "journal; `gateway/README.md`, `engine/README.md`, `BUILDING.md` and the packages' READMEs."
)


def subsection(values):
    return "\n\n".join([H8, wrap(S8), bullets(ITEMS8), S8B, bullets([t.format(**values) for t in ITEMS8B]),
                        wrap(S8C)])


VALUES = {
    "win_checks": ("11 engine diagnostics, 43 gateway check programs and 32 page checks pass, and the run's 13 "
                   "compiler "
                   "warnings all lie in another check, `correlation_check.cpp`"),
    "port_checks": "32",
    "lockin_checks": "71 checks",
    "meters_checks": "145",
    "options_checks": "78",
    "pkg_checks": "123",
    "linux": ("`build.sh --checks` of the branch built in a scratch home without a compiler warning; "
              "`platform_checks` (the names `/scm-<uid>-engine` to `/scm-<uid>-engine-100`), `port_search_check` "
              "(32), `lockin_disk_check` (71), `meters_log_check` (145) and `options_check.py` (78, with the launcher "
              "compiled alone) pass; and `parent_check_linux.cpp` (7 checks) found the running copy's engine started "
              "by a launcher, neither the check's own process nor that launcher itself, and `pick_instance` took "
              "instance 2 with nothing to use."),
}


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(subsection(VALUES) + "\n", encoding="utf-8", newline="\n")
        print("preview written")
        return
    path = Path("notes/framework/framework_plan.md")
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    assert "\n### 148.8 " not in text and "\n### 148.7 " in text and "\n## 149. " not in text
    text = text.rstrip("\n") + "\n\n" + subsection(VALUES) + "\n"
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("Section 148.8 appended")


if __name__ == "__main__":
    main()

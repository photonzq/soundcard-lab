"""Headless Edge started by the render checks, ended in full and never reused (framework_plan.md, Section 36.9).

Edge's launcher hands over to a browser process of its own, so ending the process a check started left the browser
running; 43 such browsers had piled up, holding the debugging ports (9333, 9334, 9245), and a later check that asked
for the same port talked to an old browser: its stale page and its log, whose "WebSocket connection refused" entries
were the render checks' unexplained failures, and in generator_render_check a diagram never drawn.

page_render_check.py gains two helpers that every check which starts Edge now uses:
  free_port(port)     the port asked for if nothing listens there, else a free one, so a check never reaches a browser
                      it did not start;
  stop_edge(profile)  ends every Edge process whose command line names the check's own temporary profile.
Each check sets args.cdp_port = free_port(args.cdp_port) before starting Edge and calls stop_edge(profile) before it
removes the profile.

Argument: the repository root.
"""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1]) / "frontend" / "checks"

HELPERS = '''

def free_port(port):
    """The port asked for when nothing listens on it at 127.0.0.1, else a free one the system gives: a check must not
    reach a browser (or a server) it did not start, such as a headless Edge left from an earlier run."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return port
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def stop_edge(profile):
    """Ends every Edge process whose command line names this temporary profile. Edge's launcher hands over to a browser
    process of its own, so ending the process a check started leaves the browser running, holding its debugging port."""
    import psutil
    key = str(profile).lower()
    for p in psutil.process_iter(["name", "cmdline"]):
        try:
            if (p.info["name"] or "").lower() == "msedge.exe" and key in " ".join(p.info["cmdline"] or []).lower():
                p.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
'''

# where each check reaches page_render_check: a module alias, or names imported from it
ALIAS = {"all_pages_render_check.py": "prc.", "calibration_end_to_end_check.py": "prc.",
         "input_filter_end_to_end_check.py": "prc.", "persistence_render_check.py": "PR.",
         "generator_render_check.py": "", "lockin_page_render_check.py": "", "passthrough_render_check.py": "",
         "page_render_check.py": ""}

for name, prefix in ALIAS.items():
    p = root / name
    s = p.read_text(encoding="utf-8")
    if name == "page_render_check.py":
        anchor = "\nasync def wait_for_page("
        if s.count(anchor) != 1:
            sys.exit("page_render_check.py: wait_for_page not found once")
        s = s.replace(anchor, HELPERS + "\n" + anchor, 1)
    elif prefix == "":
        m = re.search(r"from page_render_check import ([^\n#]+?)(  # noqa: E402.*)?\n", s)
        if not m:
            sys.exit(f"{name}: the import from page_render_check not found")
        s = s[:m.start(1)] + m.group(1) + ", free_port, stop_edge" + s[m.end(1):]
    # before Edge starts: a debugging port no other browser holds
    m = re.search(r"\n([ \t]*)edge = subprocess\.Popen\(", s)
    if not m or s.count("edge = subprocess.Popen(") != 1:
        sys.exit(f"{name}: the Edge start not found once")
    ind = m.group(1)
    s = s[:m.start()] + f"\n{ind}args.cdp_port = {prefix}free_port(args.cdp_port)" + s[m.start():]
    # before the profile is removed: every process of this Edge ended
    m = re.search(r"\n([ \t]*)shutil\.rmtree\(profile, ignore_errors=True\)", s)
    if not m or s.count("shutil.rmtree(profile, ignore_errors=True)") != 1:
        sys.exit(f"{name}: the profile's removal not found once")
    ind = m.group(1)
    s = s[:m.start()] + f"\n{ind}{prefix}stop_edge(profile)" + s[m.start():]
    p.write_text(s, encoding="utf-8", newline="")
    print(f"{name}: wired")

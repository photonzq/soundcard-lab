"""Plan Section 141: on Linux the launcher opens the page in a browser only when a desktop session can show it, the
cases for the user (nothing built). The user asked: "on linux, can it detect whether a GUI session is active? and only
start browser when active". Each edit of a shared file (the plan, the archive README, .gitignore) is a function of its
text, so that commit_launcher_browser.py applies the same edits to the committed versions; the working files get them
right before the commit.

Run:  python notes_launcher_browser.py --preview OUT.md   (the section alone, for the checks)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import bullets, wrap  # noqa: E402

HEAD = ("## 141. On Linux the launcher opens the page in a browser only when a desktop session can show it: the "
        "cases")

INTRO = (
    "The user asked whether the launcher can tell on Linux that a desktop session is active, and start the browser "
    "only then: \"on linux, can it detect whether a GUI session is active? and only start browser when active\". "
    "Today the launcher runs `xdg-open` with the page's address whatever session it runs in (Section 141.1), so a "
    "start over SSH runs it too, with no display in its environment. This section gives what the Linux test computer "
    "shows (Section 141.2), three ways to decide (Section 141.3, Figures 411 to 413), what each does where the "
    "launcher is started (Table 341), and the cases for the user (Section 141.4). Nothing in it is built."
)

S1_HEAD = "### 141.1 The launcher calls xdg-open whatever session it runs in"

S1_A = (
    "The packaged launcher (`launcher/launcher.cpp`, `open_browser`) runs `xdg-open` with the page's address once its "
    "gateway holds the port and answers there (Section 38.10), unless `--no-browser` is given (Section 38.2). It looks "
    "at no display, and it sends the output of `xdg-open` to `/dev/null`, so a failure there is silent. The "
    "developer script `start.sh` already decides: it runs `xdg-open` only when `DISPLAY` or `WAYLAND_DISPLAY` is set, "
    "and otherwise says \"no desktop session here (neither DISPLAY nor WAYLAND_DISPLAY is set): open <address> in a "
    "browser.\""
)

S1_B = (
    "Without a display, what `xdg-open` does depends on the desktop and on the browser. On the Linux test computer an "
    "SSH session shares the user's D-Bus session bus with the desktop session, and xdg-utils 1.1.3 recognises GNOME "
    "by asking that bus whether `org.gnome.SessionManager` has an owner (`/usr/bin/xdg-open`, line 431). It then runs "
    "`gio open`, which starts the default browser, Chrome there, with the SSH session's environment, which names no "
    "display. What Chrome then does was not tried, so that no browser window opened on that computer's screen."
)

S2_HEAD = "### 141.2 On the Linux test computer, logind reports an active desktop in which no shell runs"

S2_A = (
    "These were read on the Linux test computer over SSH, without starting anything:"
)

S2_ITEMS = [
    "The SSH session has `XDG_SESSION_TYPE=tty`, neither `DISPLAY` nor `WAYLAND_DISPLAY`, and a "
    "`DBUS_SESSION_BUS_ADDRESS` that names the user's bus in `/run/user/1000`.",
    "logind holds four sessions of the user: the desktop session that GDM logs in automatically (type wayland, on "
    "seat0, active, not locked), which `loginctl show-user` names as the user's display session, and three SSH "
    "sessions (type tty, remote).",
    "GNOME Shell does not run in that desktop session, and the user's runtime folder holds no Wayland socket; "
    "gnome-session and its helpers do run. logind's record of the session (type wayland, active) therefore does not "
    "show that a desktop is drawn on the screen.",
    "Of the desktop's programs, only the session's leader and gnome-session itself are in the session's scope "
    "(`session-1.scope`). Its helpers (`gnome-session-ctl`, the session manager's service, the calendar server) run "
    "under the user's service manager (`user@1000.service`), and logind gives such a program no session. GNOME "
    "Terminal 3.52 starts the same way: its D-Bus service names `gnome-terminal-server.service`, a unit of the user's "
    "service manager.",
    "The default handler of http addresses is Chrome (`google-chrome.desktop`, and `x-www-browser` points to it), "
    "with no text-mode `www-browser`. `xdg-desktop-portal`, `gdbus` and `loginctl` are installed.",
]

S3_HEAD = "### 141.3 Three ways to decide whether a desktop can show the page"

S3_ITEMS = [
    "**A. The launcher's own environment.** The launcher runs `xdg-open` only when `DISPLAY` or `WAYLAND_DISPLAY` is "
    "set in its own environment, as `start.sh` does (Figure 411), and otherwise prints why and the address. Every "
    "program of a desktop session has one of them, a terminal and the file manager included; none started over SSH, "
    "by cron or as a service has either. With X forwarding (`ssh -X`), `DISPLAY` names the forwarded display, and "
    "the browser opens on the SSH client's screen through the connection, slowly. A terminal multiplexer started on "
    "the desktop and attached later over SSH keeps the desktop's `DISPLAY`, so the browser then opens on the "
    "computer's own screen. It needs no other program than `xdg-open`.",
    "**B. logind's record of the launcher's own session.** The launcher would ask logind for the session its process "
    "belongs to and run `xdg-open` when that session is a desktop one (type x11 or wayland) and active (Figure 412). "
    "Rejected: a program that the desktop starts through the user's service manager belongs to no session "
    "(Section 141.2), GNOME Terminal among them, so a launcher started from a desktop terminal would find none. The "
    "variable `XDG_SESSION_TYPE`, which `pam_systemd` sets for a session's programs, would avoid the lookup but tells "
    "no more than case A, and it misses an X server started by hand from a text console, whose session type stays "
    "tty.",
    "**C. The user's desktop session on the computer.** Whoever started the launcher, it would ask logind for the "
    "user's display session and open the page there when that session is a desktop one, active and not locked, and "
    "its display server is present: a Wayland socket in the user's runtime folder or an X display (Figure 413). The "
    "page would be opened through the desktop portal (`org.freedesktop.portal.OpenURI` on the user's session bus, for "
    "example with `gdbus call`), which starts the default browser inside the desktop session. Over SSH this opens the "
    "browser on the computer's own screen, not where the SSH user sits; on a computer whose desktop logs in by itself "
    "and never locks, as the Linux test computer's does, every start opens a window there. The test of the display "
    "server is needed, since logind reports an active wayland session there in which no shell runs. It needs "
    "`loginctl` (or the sd-login library) and `gdbus`, both present where systemd and GNOME are.",
]

S3_B = (
    "In each case the launcher says in its terminal why it did not open the browser, and gives the address, as "
    "`start.sh` does; `--no-browser` keeps its meaning. Table 341 follows each case through the situations in which "
    "the launcher is started."
)

FIG_A = (
    "![Figure 411](figures/framework_launcher_browser_env.png)\n\n"
    "*Figure 411. Case A: the launcher runs `xdg-open` when its own environment names a display (`DISPLAY` or "
    "`WAYLAND_DISPLAY`), so the browser opens on the screen it was started from; otherwise it prints why and the "
    "page's address.*"
)
FIG_B = (
    "![Figure 412](figures/framework_launcher_browser_own_session.png)\n\n"
    "*Figure 412. Case B, rejected: logind's record of the launcher's own session decides. A program that the desktop "
    "starts through the user's service manager, a GNOME terminal among them, belongs to no session, so a launcher "
    "started on the desktop would print the address only.*"
)
FIG_C = (
    "![Figure 413](figures/framework_launcher_browser_desktop.png)\n\n"
    "*Figure 413. Case C: the user's desktop session on the computer decides, whoever started the launcher. When "
    "logind reports it active and unlocked and its display server is present, the desktop portal opens the page on "
    "the computer's own screen; otherwise the launcher prints why and the address.*"
)

TABLE = "\n".join([
    wrap("*Table 341. What each case does where the launcher is started. \"Address only\": no browser is started, "
         "and the terminal says why and gives the page's address.*"),
    "",
    "| Where the launcher is started | A. Own environment | B. Own logind session (rejected) | C. The user's desktop "
    "session |",
    "|---|---|---|---|",
    "| In a terminal or from the file manager of the desktop, which is active | Opens on that desktop | Address only: "
    "on GNOME the terminal's programs have no session | Opens on that desktop |",
    "| Over SSH, with no one logged in at the desktop | Address only | Address only | Address only |",
    "| Over SSH, the user's desktop logged in, active and unlocked | Address only | Address only | Opens on the "
    "computer's own screen |",
    "| Over SSH, the user's desktop locked | Address only | Address only | Address only |",
    "| Over SSH with X forwarding (`ssh -X`) | Opens on the SSH client's screen through the connection | Address only: "
    "the session type is tty | As over SSH without it |",
    "| A terminal multiplexer started on the desktop, attached later over SSH | Opens on the computer's own screen: "
    "the desktop's `DISPLAY` stays | Address only | As over SSH |",
    "| As a service or from cron | Address only | Address only | Opens on the computer's own screen when the user's "
    "desktop is active and unlocked |",
    "| The desktop logged in but its shell not running, as on the Linux test computer | Address only over SSH | "
    "Address only | Address only, by the test of the display server |",
])

S4_HEAD = "### 141.4 The cases for the user"

S4_ITEMS = [
    "**Which test decides:** case A, the launcher's own environment, or case C, the user's desktop session on the "
    "computer. Case B is rejected.",
    "**A flag that opens the page whatever the test says:** `--browser` beside `--no-browser`, for X forwarding under "
    "case C or a desktop that the test misses; or no new flag.",
]

S4_B = (
    "Recommendation: case A, without a new flag. The page then opens where the person who started the program sits, "
    "over SSH the address is printed for the browser that person uses, the launcher needs no other program than "
    "`xdg-open`, and `start.sh` already behaves this way. Case C suits a computer whose screen someone watches while "
    "it is run from elsewhere; elsewhere it opens windows on a screen that no one may be looking at. On Windows the "
    "launcher stays as it is. Whichever is chosen, `packaging/README-linux.txt` and the launcher's usage text say "
    "what it does, and `package_check_linux.py` checks the line printed without a desktop."
)


def section():
    figs = [f.split("\n\n", 1)[0] + "\n\n" + wrap(f.split("\n\n", 1)[1]) for f in (FIG_A, FIG_B, FIG_C)]
    parts = [HEAD, wrap(INTRO), S1_HEAD, wrap(S1_A), wrap(S1_B), S2_HEAD, wrap(S2_A), bullets(S2_ITEMS), S3_HEAD,
             bullets(S3_ITEMS), *figs, wrap(S3_B), TABLE, S4_HEAD, bullets(S4_ITEMS), wrap(S4_B)]
    return "\n\n".join(parts)


def edit_plan(text):
    assert "\n## 141." not in text, "Section 141 is already in the plan"
    assert "\n## 140." in text
    return text.rstrip("\n") + "\n\n" + section() + "\n"


ROWS = [
    "## The browser opened on Linux only where a desktop can show it (`launcher_browser/`, plan Section 141)",
    "",
    "| Script | Purpose | Output |",
    "|---|---|---|",
    "| `launcher_browser/fig_launcher_browser.py` | Figures 411 to 413: the flow of cases A (the launcher's own "
    "environment), B (logind's record of its own session, rejected) and C (the user's desktop session, through the "
    "desktop portal), with `flow_style.py`'s layout check. | `../figures/framework_launcher_browser_*.png`; the PDFs "
    "in `../research_records/launcher_browser/local/` |",
    "| `launcher_browser/notes_launcher_browser.py` | Plan Section 141 and these rows; each edit a function of the "
    "text, which the commit applies to the committed versions. `--preview OUT.md` writes the section alone. | "
    "Historical |",
    "| `launcher_browser/commit_launcher_browser.py` | The commit of Section 141, its figures and scripts through a "
    "temporary index: the plan, this README and `.gitignore` as main's versions with these edits alone. | Historical |",
]


def edit_readme(text):
    assert "(`launcher_browser/`" not in text
    return text.rstrip("\n") + "\n\n" + "\n".join(ROWS) + "\n"


IGNORE = "notes/framework/research_records/launcher_browser/local/"


def edit_gitignore(text):
    assert IGNORE not in text
    return text.rstrip("\n") + "\n" + IGNORE + "\n"


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(section() + "\n", encoding="utf-8", newline="\n")
        print("preview written")
    else:
        print(__doc__)

"""After texts_settings.py: the lines it left longer than 120 characters rewrapped (the gateway's comment on POST
/shutdown, the launcher's comment on stopping and its usage text, the header's comment on Shut down, perf_profile.py's
description of --set, the frontend README's Display settings paragraph). Run from the repository's root.
"""
import textwrap
from pathlib import Path


def edit(path, old, new):
    p = Path(path); b = p.read_bytes(); crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    assert s.count(old) == 1, (path, old[:60])
    s = s.replace(old, new)
    if crlf: s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print("rewrapped", path)


def comment(text, indent="", width=120):
    return "\n".join(textwrap.wrap(text, width=width, initial_indent=indent + "// ", subsequent_indent=indent + "// ",
                                   break_long_words=False, break_on_hyphens=False)) + "\n"


def main():
    old = """// POST /shutdown (interfaces.md, Section 8): the engine and the gateway stop, each as on its own Ctrl+C, so that a
// program started on a computer reached over the network can be ended from the page (Shut down in the pages' Settings
// dialog, behind a question). Tones, sources and the meters' bank go off as at the gateway's own stop, the engine gets SHUTDOWN (code
// 99), its link is closed so that nothing more is sent to it, and the gateway answers and then ends its loop. A launcher
// that started both sees them end and ends too. The body carries no parameters, as for /stop.
"""
    edit("gateway/src/gw_core.cpp", old, comment(" ".join(l[3:] for l in old.strip("\n").split("\n"))))
    old = """// Stopping: Ctrl+C, Shut down in the pages' Settings (the gateway's POST /shutdown, which stops the engine and the gateway),
// closing the console window and logging off on Windows, or either program ending stops both, each as on its own
// Ctrl+C (the engine ramps its output down and puts back the endpoints' settings; the gateway closes its pages). One
// that has not ended 10 s later is ended outright. On Linux a hang-up does not stop them (below).
"""
    edit("launcher/launcher.cpp", old, comment(" ".join(l[3:] for l in old.strip("\n").split("\n"))))
    edit("launcher/launcher.cpp",
         '''        "in the default browser. Ctrl+C, or Shut down in the pages' Settings, stops both; so does closing this window on\\n"
        "Windows, while on Linux closing the terminal or ending the SSH session leaves both running.\\n\\n"''',
         '''        "in the default browser. Ctrl+C, or Shut down in the pages' Settings, stops both; so does closing this\\n"
        "window on Windows, while on Linux closing the terminal or ending the SSH session leaves both running.\\n\\n"''')
    old = """    // Once the page has shut the instrument down (Shut down in the Settings dialog), the line says so whatever comes after:
    // the connection's loss that follows is the shutdown, not trouble to retry.
"""
    edit("frontend/web/header.js", old, comment(" ".join(l.strip()[3:] for l in old.strip("\n").split("\n")), "    "))
    edit("frontend/tools/perf_profile.py",
         """measures the scope's persistence (colour grading), for example; a checkbox takes "true" or "false". The header's
Settings dialog's Display section is on every page: --set main:hdr-redraw=15 caps the plots' redraws at 15 a second and --set
main:hdr-lowpower=true draws at one pixel per point (display.js); they then hold for the pages measured after it.""",
         """measures the scope's persistence (colour grading), for example; a checkbox takes "true" or "false". The Display
section of the header's Settings dialog is on every page: --set main:hdr-redraw=15 caps the plots' redraws at 15 a
second and --set main:hdr-lowpower=true draws at one pixel per point (display.js); they then hold for the pages
measured after it.""")
    edit("frontend/README.md",
         """computer, try **15 frames/s** under
**Plot redraws**. On a high-density screen, **Low-power drawing** also reduces the number of pixels the
browser paints.""",
         """computer, try **15 frames/s** under **Plot redraws**. On a high-density screen, **Low-power drawing** also reduces
the number of pixels the browser paints.""")


if __name__ == "__main__":
    main()

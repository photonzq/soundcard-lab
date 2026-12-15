"""The programs' and the READMEs' words for the controls that moved into the header's Settings dialog
(frontend/web/settings.js; framework_plan.md, Section 78): the gateway's status details (no input open; a device lost),
the engine's start-up lines without an endpoint, the launcher's usage and Page lines and its header comment, the header's
comment on Shut down, the package READMEs' Stopping and Running over SSH, the package checks' names for Shut down, the
frontend README's Display settings, and perf_profile.py's description of --set. Each file keeps its line endings; each
replacement must match once. Run from the repository's root.
"""
from pathlib import Path

EDITS = {
    "gateway/src/gw_core.cpp": [
        ('''                      "The engine runs without an input. Plug the device in, press Refresh the device list in the main "
                      "page's Input panel, and choose it in its Device list.");''',
         '''                      "The engine runs without an input. Plug the device in, open Settings (the gear at the top right "
                      "of any page), press Refresh the device list and choose it in the Input list.");'''),
        ('''                      "saved. Reconnect the device, then press Reopen in the main page's Input or Output panel, or "
                      "choose another device there.");''',
         '''                      "saved. Reconnect the device, then press Reopen input or Reopen output in Settings (the gear at "
                      "the top right of any page), or choose another device there.");'''),
        ('''// program started on a computer reached over the network can be ended from the page (the main page's Shut down, behind
// a question).''',
         '''// program started on a computer reached over the network can be ended from the page (Shut down in the pages' Settings
// dialog, behind a question).'''),
    ],
    "engine/apps/engine_main.cpp": [
        ("the engine runs without an input; plug the device in, refresh the device list and choose it on the main page\\n\", err);\n    bool have_ren_id",
         "the engine runs without an input; plug the device in, refresh the device list and choose it in a page's Settings\\n\", err);\n    bool have_ren_id"),
        ("the engine runs without an output; plug the device in, refresh the device list and choose it on the main page\\n\", err);\n    // Probe",
         "the engine runs without an output; plug the device in, refresh the device list and choose it in a page's Settings\\n\", err);\n    // Probe"),
        ('''            std::printf("capture stream: %s; the engine runs without an input; plug the device in, refresh the device list and choose it on the main page\\n", err);''',
         '''            std::printf("capture stream: %s; the engine runs without an input; plug the device in, refresh the device list and choose it in a page's Settings\\n", err);'''),
        ('''            std::printf("render stream: %s; the engine runs without an output; plug the device in, refresh the device list and choose it on the main page\\n", err);''',
         '''            std::printf("render stream: %s; the engine runs without an output; plug the device in, refresh the device list and choose it in a page's Settings\\n", err);'''),
    ],
    "launcher/launcher.cpp": [
        ('''// Stopping: Ctrl+C, the main page's Shut down (the gateway's POST /shutdown, which stops the engine and the gateway),''',
         '''// Stopping: Ctrl+C, Shut down in the pages' Settings (the gateway's POST /shutdown, which stops the engine and the gateway),'''),
        ('''        "in the default browser. Ctrl+C, or Shut down on the main page, stops both; so does closing this window on\\n"''',
         '''        "in the default browser. Ctrl+C, or Shut down in the pages' Settings, stops both; so does closing this window on\\n"'''),
        ('''        if (up) say("Page: %s  (Ctrl+C, closing this window or Shut down on the main page stops the gateway and the "
                    "engine.)", url.c_str());''',
         '''        if (up) say("Page: %s  (Ctrl+C, closing this window or Shut down in the page's Settings stops the gateway and "
                    "the engine.)", url.c_str());'''),
        ('''                say("Page: %s  (Ctrl+C, or Shut down on the main page, stops the gateway and the engine; closing "
                    "the terminal does not.)", url.c_str());''',
         '''                say("Page: %s  (Ctrl+C, or Shut down in the page's Settings, stops the gateway and the engine; "
                    "closing the terminal does not.)", url.c_str());'''),
    ],
    "frontend/web/header.js": [
        ('''    // Once the page has shut the instrument down (the main page's Shut down), the line says so whatever comes after:''',
         '''    // Once the page has shut the instrument down (Shut down in the Settings dialog), the line says so whatever comes after:'''),
    ],
    "packaging/README-linux.txt": [
        ('''  Press Ctrl+C in the terminal, or click Shut down in the main page's Engine panel, which asks first. The engine ramps
  its output down and the gateway closes its pages.''',
         '''  Press Ctrl+C in the terminal, or click Shut down in Settings (the gear at the top right of every page), which asks
  first. The engine ramps its output down and the gateway closes its pages.'''),
        ('''  Shut down on the main page, or with `pkill -INT -x soundcardlab` on this computer.''',
         '''  Shut down in a page's Settings, or with `pkill -INT -x soundcardlab` on this computer.'''),
    ],
    "packaging/README-windows.txt": [
        ('''  Press Ctrl+C in the window, close it, or click Shut down in the main page's Engine panel, which asks first. The
  engine ramps its output down''',
         '''  Press Ctrl+C in the window, close it, or click Shut down in Settings (the gear at the top right of every page),
  which asks first. The engine ramps its output down'''),
    ],
    "packaging/package_check_linux.py": [
        ("programs keep running and the page answers; then the main page's Shut down (POST /shutdown) stops them;",
         "programs keep running and the page answers; then Shut down in the pages' Settings (POST /shutdown) stops them;"),
        ("names both addresses; then the main page's Shut down stops both programs.",
         "names both addresses; then Shut down stops both programs."),
        ('''    """The main page's Shut down: POST /shutdown with an empty JSON body; the HTTP status, or None."""''',
         '''    """Shut down in the pages' Settings: POST /shutdown with an empty JSON body; the HTTP status, or None."""'''),
        ('''        code = shutdown(port)
        check("the main page's Shut down, POST /shutdown, is answered (HTTP status)", code == 200, str(code))
    elif how == "shutdown":
        code = shutdown(port)
        check("the main page's Shut down, POST /shutdown, is answered (HTTP status)", code == 200, str(code))''',
         '''        code = shutdown(port)
        check("Shut down in the pages' Settings, POST /shutdown, is answered (HTTP status)", code == 200, str(code))
    elif how == "shutdown":
        code = shutdown(port)
        check("Shut down in the pages' Settings, POST /shutdown, is answered (HTTP status)", code == 200, str(code))'''),
        ('''    run_case("3. The terminal closed, then Shut down on the main page", root / "soundcardlab", root, a.port,''',
         '''    run_case("3. The terminal closed, then Shut down in Settings", root / "soundcardlab", root, a.port,'''),
        ('''    run_case("5. IPv6 as well (--ipv6), then Shut down on the main page", root / "soundcardlab", root, a.port,''',
         '''    run_case("5. IPv6 as well (--ipv6), then Shut down in Settings", root / "soundcardlab", root, a.port,'''),
    ],
    "packaging/package_check_windows.py": [
        ("  4. the main page's Shut down (POST /shutdown): the engine and the gateway stop, and the launcher ends;",
         "  4. Shut down in the pages' Settings (POST /shutdown): the engine and the gateway stop, and the launcher ends;"),
        ("names both addresses; then the main page's Shut down stops both programs.",
         "names both addresses; then Shut down stops both programs."),
        ('''    """The main page's Shut down: POST /shutdown with an empty JSON body; the HTTP status, or None."""''',
         '''    """Shut down in the pages' Settings: POST /shutdown with an empty JSON body; the HTTP status, or None."""'''),
        ('''        check("the main page's Shut down, POST /shutdown, is answered (HTTP status)", code == 200, str(code))''',
         '''        check("Shut down in the pages' Settings, POST /shutdown, is answered (HTTP status)", code == 200, str(code))'''),
        ('''    run_case("5. Shut down on the main page", root / "soundcardlab.exe", root, a.port, log_dir / "shutdown.txt",''',
         '''    run_case("5. Shut down in Settings", root / "soundcardlab.exe", root, a.port, log_dir / "shutdown.txt",'''),
        ('''    run_case("6. IPv6 as well (--ipv6), then Shut down on the main page", root / "soundcardlab.exe", root, a.port,''',
         '''    run_case("6. IPv6 as well (--ipv6), then Shut down in Settings", root / "soundcardlab.exe", root, a.port,'''),
    ],
    "frontend/README.md": [
        ('''The gear beside the output indicator opens **Display**. For a slower computer, try **15 frames/s** under''',
         '''The gear beside the output indicator opens **Settings**, whose **Display** section holds these. (Its **Audio
interface** section chooses the input's and the output's device, mode and rate and opens them again after a device was
unplugged, and its **Engine** section has Shut down; `notes/framework/interfaces.md`, Section 9.7.) For a slower
computer, try **15 frames/s** under'''),
    ],
    "frontend/tools/perf_profile.py": [
        ("Display dialog is on every page: --set main:hdr-redraw=15 caps the plots' redraws at 15 a second and --set",
         "Settings dialog's Display section is on every page: --set main:hdr-redraw=15 caps the plots' redraws at 15 a second and --set"),
    ],
}


def main():
    for path, pairs in EDITS.items():
        p = Path(path)
        raw = p.read_bytes()
        crlf = b"\r\n" in raw
        s = raw.decode("utf-8").replace("\r\n", "\n")
        for old, new in pairs:
            if s.count(old) != 1:
                raise SystemExit(f"{path}: expected one match, found {s.count(old)}: {old[:70]!r}")
            s = s.replace(old, new)
        if crlf:
            s = s.replace("\n", "\r\n")
        p.write_bytes(s.encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()

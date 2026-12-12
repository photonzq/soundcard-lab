"""The preview's phase-trigger settings (gen_ref, gen_number, gen_phase_deg; interfaces.md, Section 8.9) in the
gateway's default state and in the settings the Files page saves with the preview's traces. Argument: the work tree.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, old, new):
    p = root / rel
    b = p.read_bytes()
    crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    if s.count(old) != 1:
        sys.exit(f"{rel}: passage not found once: {old[:70]!r}")
    s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: 1 edit")


edit("gateway/src/state_defaults.inc",
     '"preview":{"average":0,"channel":0,"level":0.0,"nfft":8192,',
     '"preview":{"average":0,"channel":0,"gen_number":0,"gen_phase_deg":0.0,"gen_ref":"tone","level":0.0,"nfft":8192,')
edit("gateway/src/files.cpp",
     'return settings_copy(d, "preview", {"span", "trigger", "channel", "level", "nfft", "window", "average", "pixels"},',
     'return settings_copy(d, "preview",\n'
     '                         {"span", "trigger", "channel", "level", "gen_ref", "gen_number", "gen_phase_deg", "nfft",\n'
     '                          "window", "average", "pixels"},')

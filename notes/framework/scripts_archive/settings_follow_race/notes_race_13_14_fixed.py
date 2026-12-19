"""The notes for the fixes of RACE-13 and RACE-14: interfaces.md Section 36.1 (what each page sends of the forms the
gateway keeps, and follow.js) and race_audit.md (Table 1's rows and Table 6's rows fixed, the user's choice of 13-A,
14-A and 14-B). Keeps the files' line ends. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{rel}: not found once: {a[:80]!r}")
        s = s.replace(a, b)
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


edit("notes/framework/interfaces.md", [
    ("| `fra.js` sends each change of its form and follows the state, a field with the focus left alone |",
     "| `fra.js` sends the fields of its form that changed and follows the state, a field with the focus or one sent and not yet shown left alone (below) |"),
    ("| `sweeps.js` sends each change after the first state and follows the state |",
     "| `sweeps.js` sends the fields that changed after the first state, and follows the state as `fra.js` does |"),
    ("| `meters.js` adopts it at the first state or seeds it, then sends the interval, the harmonic fit and the log's traces; it no longer sends them at each connection |",
     "| `meters.js` adopts it at the first state or seeds it, then sends the interval, the harmonic fit and the log's traces; it no longer sends them at each connection; a layout it sent is held against a state that does not show it yet (below) |"),
    ("| `{type: \"spectrum_view\", units, octave_bands, band_power}`; the fields given replace the kept ones whole | `app.js` sends each change of the six controls and follows the state |",
     "| `{type: \"spectrum_view\", units, octave_bands, band_power, level_axis, sg_level_axis}`; the fields given replace the kept ones whole | `app.js` sends the views that changed and follows the state as `fra.js` does |"),
    ("""Two more pages follow the gateway at every state, not only at the first: the main page follows the spectrum's""",
     """The FRA, Sweeps and main pages send these forms and follow them through `follow.js` (`ScmFollow.form`), loaded after
`replies.js`, which keeps for each top-level field the value the gateway was last seen to hold and the fields the page
sent (race_audit.md, RACE-13 and RACE-14). A change sends only the fields that differ from the gateway's values, all of
them while the gateway holds none, so that a value typed while a state came is sent when its field is left and a field
the page did not change is never sent back. At each state a field this page sent and the state does not show yet is
left as it is, for up to 3 s (`HOLD_MS`), after which the gateway's value comes in, since another page or a preset may
have set it; the field with the focus is left alone as before. A new connection starts with nothing known. The Meters
page holds its layout the same way, and the Impedance page sends a member of a resistor's group (`r`, `std`: `ohm`,
`extra`, `c_pf`, `l_nh`) alone, which the gateway merges into the group.

Two more pages follow the gateway at every state, not only at the first: the main page follows the spectrum's"""),
])

edit("notes/framework/race_audit.md", [
    ("| RACE-13 | open: found after the audit from the user's report on the FRA's level; reproduced on the FRA, Sweeps and main pages; options in Table 8 |",
     "| RACE-13 | fixed (option 13-A, with 14-A and 14-B): `frontend/web/follow.js` (`ScmFollow.form`) keeps what the gateway was last seen to hold, so a field typed while a state came is not counted as sent and goes at the blur; on the FRA, Sweeps and main pages (`fra.js`, `sweeps.js`, `app.js`); fra_page_check, sweeps_page_check and page_logic_check type with the focus, deliver a state and check the message sent at the blur and the field after the next state; all 27 page checks pass |"),
    ("| RACE-14 | open: reproduced on the FRA page; options in Table 8 |",
     "| RACE-14 | fixed (options 14-A and 14-B): on the same three pages a field sent is held against a state that does not show it yet, for up to 3 s, and a change sends only the fields that differ from the gateway's; the Meters page's layout is held the same way, and the Impedance page sends a resistor's member alone; the four check programs deliver a stale state with the clock stopped and check the field and the next message; all 27 page checks pass |"),
    ("""13-A with 14-A and 14-B are recommended: they stay in the pages, they close both interleavings, and 14-B also covers two
pages open on the same form.""",
     """13-A with 14-A and 14-B are recommended: they stay in the pages, they close both interleavings, and 14-B also covers two
pages open on the same form. The user chose them, on all the pages concerned; Table 6 says where they stand. The
reproduction scripts (`scripts_archive/settings_follow_race/repro_*.py`) were written against the check harnesses as
they were before the fix; the checks that now take their place are in the harnesses themselves."""),
])

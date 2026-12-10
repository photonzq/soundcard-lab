"""frontend/checks/genfilter_check.py, part 8 (the Generator page's rows): the rows now begin with the inputs' rows
(source6 and source7, interfaces.md Section 25.5), a slot shown for its filter is source4 instead of source6, and checks
of the inputs' rows follow the existing ones: their defaults, the state's "inputs", Add never taking them, remove and
convert refused, a source message that cannot change their kind or input, and the offset measurement's free slots.
Run from the repository root:  python notes/framework/scripts_archive/frontend_edits/input_rows_genfilter_check.py .
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "checks" / "genfilter_check.py"
s = p.read_text(encoding="utf-8")
if "IN = gw._input_slots()" in s:
    sys.exit("already edited")

edits = [
    ('    check_true("one row at first: the tone generator and the FRA excitation", rows() == ["tone0", "fra"], str(rows()))',
     '    IN = gw._input_slots()\n'
     '    check_true("the inputs\' slots: source6 for input 1, source7 for input 2", IN == ["source6", "source7"], str(IN))\n'
     '    check_true("one row at first besides the inputs\' rows: the tone generator and the FRA excitation",\n'
     '               rows() == IN + ["tone0", "fra"], str(rows()))'),
    ('r["ok"] and r["slot"] == "tone1" and rows() == ["tone0", "tone1", "fra"], str(rows()))',
     'r["ok"] and r["slot"] == "tone1" and rows() == IN + ["tone0", "tone1", "fra"], str(rows()))'),
    ('    await gw._gf_apply("source6", [{"kind": "notch", "freq_hz": 50.0, "q": 5.0}])\n'
     '    check_true("a slot that plays (source5) or has a filter (source6) is shown without being added",\n'
     '               rows() == ["tone0", "tone1", "tone2", "tone3", "source0", "source5", "source6", "fra"] and',
     '    await gw._gf_apply("source4", [{"kind": "notch", "freq_hz": 50.0, "q": 5.0}])\n'
     '    check_true("a slot that plays (source5) or has a filter (source4) is shown without being added",\n'
     '               rows() == IN + ["tone0", "tone1", "tone2", "tone3", "source0", "source4", "source5", "fra"] and'),
    ('    await gw._gf_off("source6")\n', '    await gw._gf_off("source4")\n'),
    ('               rows() == ["tone0", "tone1", "tone3", "tone2", "fra"], str(rows()))',
     '               rows() == IN + ["tone0", "tone1", "tone3", "tone2", "fra"], str(rows()))'),
    ('    check("every tone and source slot has a row (rows)", len(rows()), 13, 0)',
     '    check("every tone and source slot has a row: 2 inputs, tone 1, tones 2 to 4, sources 1 to 6, FRA (rows)",\n'
     '          len(rows()), 13, 0)\n'
     '    check_true("  the source slots added are source0 to source5 only",\n'
     '               sorted(s for s in gw.gen_added if s.startswith("source")) == [f"source{k}" for k in range(6)],\n'
     '               str(gw.gen_added))'),
]
for old, new in edits:
    if s.count(old) != 1:
        sys.exit(f"not found once: {old[:70]!r}")
    s = s.replace(old, new)

tail_anchor = '        check_true("an unknown action is not understood (raises for the page\'s request line)", True, str(e))\n'
if s.count(tail_anchor) != 1:
    sys.exit("tail anchor not found once")
extra = '''
    print("   the inputs' rows")
    g2 = gateway.Gateway(30.0)
    e2 = StandIn(g2)

    async def rowmsg2(**m):
        await g2.handle({"type": "generator_rows", "_socket": page, **m})
        return [m for s, m in e2.pages if m.get("type") == "generator_rows_reply"][-1]
    s6, s7 = g2.sources[6], g2.sources[7]
    check_true("input 1's slot starts as the pass-through of input 1, filtered, 0 dB, on output 1",
               (s6["kind"], s6["input"], s6["sub"], s6["gain_db"], s6["channels"]) == ("pass", 0, 0, 0.0, 1), str(s6))
    check_true("input 2's slot starts as the pass-through of input 2 on output 2",
               (s7["kind"], s7["input"], s7["channels"]) == ("pass", 1, 2), str(s7))
    check_true("the state names the inputs' slots", g2._gen_state()["inputs"] == ["source6", "source7"])
    for slot in ("source6", "source7"):
        r = await rowmsg2(action="remove", slot=slot)
        check_true(f"remove {slot}: refused, the row stays", not r["ok"] and slot in g2._gen_state()["rows"], r["message"])
        r = await rowmsg2(action="convert", slot=slot, kind="sine")
        check_true(f"convert {slot} to Sine: refused, nothing moved", not r["ok"] and r["slot"] == slot, r["message"])
    added = []
    for _ in range(12):
        r = await rowmsg2(action="add")
        if r["ok"]:
            added.append(r["slot"])
    check_true("Add takes tones 2 to 4 and sources 1 to 6, never an input's slot",
               added == ["tone1", "tone2", "tone3"] + [f"source{k}" for k in range(6)], str(added))
    e2.sent.clear()
    await g2.handle({"type": "source", "slot": 6, "kind": "white", "input": 1, "gain_db": -6.0, "on": True})
    check_true("a source message to input 1's slot keeps its kind and input, takes its gain",
               (s6["kind"], s6["input"], s6["gain_db"]) == ("pass", 0, -6.0), str(s6))
    sset = [i for c, tg, a, i in e2.sent if c == L.CMD_SOURCE_SET and tg == 6]
    check("  sent as kind 11 (pass-through, the filtered ring)", sset[-1][0] if sset else -1, L.SOURCE_KINDS["pass"], 0)
    check("  of input channel 0", sset[-1][2] if sset else -1, 0, 0)
'''
s = s.replace(tail_anchor, tail_anchor + extra)
p.write_text(s, encoding="utf-8", newline="\n")
print("edited")

r"""frontend/checks/genfilter_check.py: part 8, the Generator page's rows through the stand-in for the engine
(interfaces.md, Section 25.5): one row at first; add takes a free tone slot, then a source slot when the tones are
used, and is refused when every slot has a row; a slot that plays or has a filter is shown without being added;
remove stops the slot and sends code 96, and the tone generator and the excitation stay; convert moves the settings
and the filter from a source to a tone and back, starting the new slot when the old one played, and is refused when
no slot of the needed kind is free; the reply goes to the asking page alone. Keeps line endings.
Usage: python genrows_genfilter_check.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/checks/genfilter_check.py"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
("""     the load again after a new output stream or rate, without an engine, and the status bits of code 43.
\"\"\"""", """     the load again after a new output stream or rate, without an engine, and the status bits of code 43.
  8. The Generator page's rows (Section 25.5) through the stand-in: one row at first; add takes a free tone slot, then
     a source slot, and is refused when every slot has a row; slots that play or have a filter are shown; remove stops
     the slot and sends code 96; convert moves the settings and the filter both ways and is refused when no slot is
     free; the state's rows, added and engine_slots.
\"\"\""""),
("""def main():
""", """async def rows_checks():
    print("8. The Generator page's rows, through the stand-in")
    gw = gateway.Gateway(30.0)
    eng = StandIn(gw)
    page = object()
    rows = lambda: gw._gen_state()["rows"]
    replies = lambda: [m for s, m in eng.pages if m.get("type") == "generator_rows_reply"]

    async def rowmsg(**m):
        await gw.handle({"type": "generator_rows", "_socket": page, **m})
        return replies()[-1]
    check_true("one row at first: the tone generator and the FRA excitation", rows() == ["tone0", "fra"], str(rows()))
    r = await rowmsg(action="add")
    check_true("add: the first free tone slot, tone1, shown after the tone generator",
               r["ok"] and r["slot"] == "tone1" and rows() == ["tone0", "tone1", "fra"], str(rows()))
    check_true("  the reply to the asking page alone", all(s == [page] for s, m in eng.pages))
    await rowmsg(action="add")
    await rowmsg(action="add")
    r = await rowmsg(action="add")
    check_true("the tones used: add takes source0", r["slot"] == "source0" and rows()[-2] == "source0", str(rows()))
    check("  no command to the engine for adding rows", len(eng.sent), 0, 0)
    gw.sources[5]["on"] = True
    await gw._gf_apply("source6", [{"kind": "notch", "freq_hz": 50.0, "q": 5.0}])
    check_true("a slot that plays (source5) or has a filter (source6) is shown without being added",
               rows() == ["tone0", "tone1", "tone2", "tone3", "source0", "source5", "source6", "fra"] and
               gw._gen_state()["added"] == ["tone1", "tone2", "tone3", "source0"], str(rows()))
    gw.sources[5]["on"] = False
    await gw._gf_off("source6")
    check_true("state: rows, added and engine_slots", all(k in gw._gen_state() for k in ("rows", "added", "engine_slots")))

    print("   remove")
    await gw._gf_apply("tone2", [{"kind": "peaking", "freq_hz": 1000.0, "q": 1.0, "gain_db": 3.0}])
    gw.tones[1]["on"] = True
    eng.sent.clear()
    r = await rowmsg(action="remove", slot="tone2")
    check_true("remove tone2, which plays and has a filter: tone off (code 21 to tone 2), then code 96 to slot 2",
               [(c, tg) for c, tg, _, _ in eng.sent] == [(L.CMD_TONE_OFF, 2), (L.CMD_GEN_FILTER_OFF, 2)],
               str([(c, tg) for c, tg, _, _ in eng.sent]))
    check_true("  the row hidden, the reply ok", r["ok"] and "tone2" not in rows() and "tone2" not in gw.gf, str(rows()))
    check_true("  its settings kept for its next use (3000 Hz)", gw.tones[1]["freq_hz"] == 3000.0)
    for slot in ("tone0", "fra"):
        r = await rowmsg(action="remove", slot=slot)
        check_true(f"remove {slot}: refused, the row stays", not r["ok"] and slot in rows(), r["message"])

    print("   convert")
    s0 = gw.sources[0]
    s0.update(kind="wave", sub=2, freq=440.0, level_db=-12.0, phase_deg=30.0, channels=2, on=True)
    await gw._gf_apply("source0", [{"kind": "lowpass", "type": "butterworth", "order": 2, "corner_hz": 5000.0},
                                   {"kind": "response", "points": [[100.0, 0.0]], "taps": 15}])
    blocks = gw.gf["source0"]["blocks"]
    eng.sent.clear()
    r = await rowmsg(action="convert", slot="source0", kind="sine")
    codes = [(c, tg) for c, tg, _, _ in eng.sent]
    check_true("source0 (a playing wave) to Sine: the free tone slot tone2", r["ok"] and r["from"] == "source0" and
               r["slot"] == "tone2", str(r))
    check_true("  the source stopped first (code 41 to source 0)", codes[0] == (L.CMD_SOURCE_OFF, 0), str(codes[:2]))
    check_true("  the filter applied to tone2 (codes 93 to 95 to slot 2), then off in source0 (code 96 to slot 4)",
               (L.CMD_GEN_FILTER_APPLY, 2) in codes and codes.index((L.CMD_GEN_FILTER_APPLY, 2)) <
               codes.index((L.CMD_GEN_FILTER_OFF, 4)), str(codes))
    check_true("  then tone 2 started (code 20 to tone 2), last", codes[-1] == (L.CMD_TONE_SET, 2), str(codes[-1]))
    tset = [a for c, tg, a, _ in eng.sent if c == L.CMD_TONE_SET][-1]
    check("  its frequency carried over (Hz)", tset[0], 440.0, 0)
    check("  its level carried over: peak 10^(-12/20)", tset[1], 10 ** (-12 / 20), 1e-15)
    check("  its phase carried over (rad)", tset[2], 30.0 * 3.141592653589793 / 180.0, 1e-15)
    check("  its outputs carried over (mask)", [i for c, tg, _, i in eng.sent if c == L.CMD_TONE_SET][-1][0], 2, 0)
    check_true("  the filter's blocks moved, source0's gone", gw.gf["tone2"]["blocks"] == blocks and "source0" not in gw.gf)
    check_true("  the row in source0's place (added tone1, tone3, source0 before), source0 hidden now",
               rows() == ["tone0", "tone1", "tone3", "tone2", "fra"], str(rows()))
    eng.sent.clear()
    r = await rowmsg(action="convert", slot="tone2", kind="white")
    codes = [(c, tg) for c, tg, _, _ in eng.sent]
    check_true("tone2 back to white noise: the free source slot source0", r["ok"] and r["slot"] == "source0", str(r))
    check_true("  tone off first (code 21 to tone 2), the filter moved (code 95 to slot 4, code 96 to slot 2)",
               codes[0] == (L.CMD_TONE_OFF, 2) and (L.CMD_GEN_FILTER_APPLY, 4) in codes and
               (L.CMD_GEN_FILTER_OFF, 2) in codes, str(codes))
    sset = [(a, i) for c, tg, a, i in eng.sent if c == L.CMD_SOURCE_SET]
    check_true("  the source started (code 40 to source 0), last", codes[-1] == (L.CMD_SOURCE_SET, 0), str(codes[-1]))
    check("  as white noise, Gaussian (code 3 + 256 x 1)", sset[-1][1][0], L.SOURCE_KINDS["white"] + 256, 0)
    check("  its level carried over: rms of a sine of peak 10^(-12/20)", sset[-1][0][1], 10 ** (-12 / 20) / 2 ** 0.5,
          1e-15)
    check("  its outputs carried over (mask)", sset[-1][1][1], 2, 0)
    check("  its frequency carried over (Hz)", gw.sources[0]["freq"], 440.0, 0)
    check_true("  the filter's blocks moved back", gw.gf.get("source0", {}).get("blocks") == blocks and "tone2" not in gw.gf)
    eng.sent.clear()
    r = await rowmsg(action="convert", slot="source0", kind="sweep")
    check_true("a source to another source kind: no move (the source message changes its kind)",
               r["ok"] and r["slot"] == "source0" and not eng.sent, str(r))
    await rowmsg(action="add")  # tone2 again: every tone slot has a row
    eng.sent.clear()
    r = await rowmsg(action="convert", slot="source0", kind="sine")
    check_true("no free tone slot: Sine refused with the reason, nothing sent, the row stays a source",
               not r["ok"] and "no free tone slot" in r["message"] and not eng.sent and "source0" in rows() and
               gw.sources[0]["message"].startswith("refused"), r["message"])
    r = await rowmsg(action="convert", slot="tone0", kind="white")
    check_true("the tone generator has no choice of kind", not r["ok"], r["message"])
    for _ in range(7):
        await rowmsg(action="add")
    check("every tone and source slot has a row (rows)", len(rows()), 13, 0)
    r = await rowmsg(action="add")
    check_true("then add is refused with the reason", not r["ok"] and r["slot"] is None, r["message"])
    try:
        await gw.handle({"type": "generator_rows", "action": "swap"})
        check_true("an unknown action is not understood (raises for the page's request line)", False)
    except ValueError as e:
        check_true("an unknown action is not understood (raises for the page's request line)", True, str(e))


def main():
"""),
("""    asyncio.run(gateway_checks())
""", """    asyncio.run(gateway_checks())
    asyncio.run(rows_checks())
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")

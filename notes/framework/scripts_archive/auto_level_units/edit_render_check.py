"""frontend/checks/auto_level_render_check.py gains the target in the page's units (plan Section 173.2, design A) on the
FRA page: a state whose calibration gives input 1 a factor of 1 V/FS and input 2 none, the Units list on dBV, then the
popup's Target in dBV (-1 dBFS shown as -4.01 dBV, its top -3.01), -10 dBV sent as -6.9897 dBFS, a positive entry
turned negative, and with the reference input 2 held the field back in dBFS showing -6.99, its step "any". Exact
replacements found once; the file keeps its line ends.

    python edit_render_check.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "frontend" / "checks" / "auto_level_render_check.py"

FN = '''

# A calibration in force with a factor of 1 V/FS on input 1 and output 1, none on input 2 (interfaces.md, Section 22.3)
CAL = {"name": "check", "inputs": [{"channel": 0, "k_v_per_fs": 1.0}], "outputs": [{"channel": 0, "k_v_per_fs": 1.0}]}


async def target_units(cdp, args, live, received):
    """The FRA popup's target in the page's units (framework_plan.md, Section 173.2): in dBV through the factor of the
    input held, sent in dBFS (Eq. 570), back in dBFS for an input without a factor."""
    await live[-1].send_str(json.dumps({**STATE, "calibration": CAL}))
    await asyncio.sleep(0.4)
    for fid, v in (("fra-method", "stepped"), ("fra-mode", "single"), ("fra-response", "0"), ("fra-units", "dbv")):
        await cdp.js(set_js(fid, v))
        await asyncio.sleep(0.3)
    await cdp.js("document.getElementById('fra-auto-gear').click()")
    await asyncio.sleep(0.3)
    read = "(() => { const f = document.getElementById('fra-auto-target'); return JSON.stringify({label: " \\
           "document.getElementById('fra-auto-target-label').textContent, value: f.value, max: f.max, " \\
           "step: f.step}); })()"
    t = json.loads(await cdp.js(read))
    check("FRA, Units on dBV: the target in dBV, -1 dBFS shown as -4.01 with the top at -3.01 (factor 1 V/FS)",
          t == {"label": "Target (dBV)", "value": "-4.01", "max": "-3.01", "step": "any"}, json.dumps(t))
    del received[:]
    await cdp.js(set_js("fra-auto-target", "-10"))
    await asyncio.sleep(0.6)
    want = -10 - 20 * math.log10(1 / math.sqrt(2))  # Eq. 570 with Eq. 76's offset
    sent = None
    for m in reversed([m for m in received if m.get("type") == "fra"]):
        s = m.get("settings", m)
        if isinstance(s, dict) and isinstance(s.get("auto_level"), dict):
            sent = s["auto_level"].get("target_dbfs")
            break
    check(f"  -10 dBV sent as {want:.4f} dBFS", isinstance(sent, (int, float)) and abs(sent - want) < 1e-9, repr(sent))
    v = await cdp.js(set_js("fra-auto-target", "10"))
    check("  a positive entry turned negative while the top is under 0 dBV", v == "-10", repr(v))
    await picture(cdp, ["fra-auto-dialog"], args.pictures / "auto_level_fra_units.png")
    for fid, v in (("fra-mode", "pair"), ("fra-reference", "1")):
        await cdp.js(set_js(fid, v))
        await asyncio.sleep(0.3)
    await cdp.js(set_js("fra-auto-hold", "reference"))
    await asyncio.sleep(0.3)
    t = json.loads(await cdp.js(read))
    check("  the reference input 2 held, without a factor: back in dBFS, the same target",
          t == {"label": "Target (dBFS)", "value": "-6.99", "max": "0", "step": "any"}, json.dumps(t))
    for fid, v in (("fra-auto-hold", "response"), ("fra-mode", "single"), ("fra-units", "fs")):
        await cdp.js(set_js(fid, v))
        await asyncio.sleep(0.2)
    await cdp.js("document.getElementById('fra-auto-close').click()")


async def run(args, received, live):'''

EDITS = [
    ("\n\nasync def run(args, received, live):", FN),
    ("""            if route == "/fra":
                await drive_panel(cdp, args, live)""",
     """            if route == "/fra":
                await drive_panel(cdp, args, live)
                await target_units(cdp, args, live, received)"""),
    ("""On the FRA page also: the impulse method shows the level field's value with the setting on, the gear hidden. Each page's""",
     """On the FRA page also: the impulse method shows the level field's value with the setting on, the gear hidden; and the
target in the page's units (framework_plan.md, Section 173.2): with a calibration of 1 V/FS on input 1 and the Units
list on dBV, the target shown in dBV and sent in dBFS, back in dBFS with the reference input 2 held. Each page's"""),
]

raw = P.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
for old, new in EDITS:
    n = s.count(old)
    if n != 1:
        sys.exit(f"found {n} times: {old[:70]!r}")
    s = s.replace(old, new)
P.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", P.name)

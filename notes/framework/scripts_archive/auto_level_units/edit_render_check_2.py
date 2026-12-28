"""frontend/checks/auto_level_render_check.py for the user's cases of design A (plan Section 173.4): on the FRA page the
start level in the output's units (-15.5 dBFS shown as -18.51 dBV through 1 V/FS) and the stimulus ceiling in dBFS; on
the Sweeps page the target in dBV through the factor of the input held, sent in dBFS, its start level in dBFS as the
page's own level fields. Exact replacements found once; the file keeps its line ends.

    python edit_render_check_2.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "frontend" / "checks" / "auto_level_render_check.py"

FRA_START = '''
    s = json.loads(await cdp.js("JSON.stringify(['start', 'ceiling'].map(n => [document.getElementById("
                                "'fra-auto-' + n + '-label').textContent, document.getElementById('fra-auto-' + n).value]))"))
    check("  the start level in the output's units, -15.5 dBFS as -18.51 dBV; the stimulus ceiling in dBFS (case A1)",
          s == [["Start level (dBV)", "-18.51"], ["Stimulus ceiling (dBFS)", "-0.5"]], json.dumps(s))
    del received[:]
    await cdp.js(set_js("fra-auto-target", "-10"))'''

SWEEPS_FN = '''

async def sweeps_units(cdp, args, live, received):
    """The Sweeps popup's target in the page's units through the factor of the input held, sent in dBFS; its start
    level in dBFS as the page's own level fields (framework_plan.md, Section 173.4, case A2)."""
    await live[-1].send_str(json.dumps({**STATE, "calibration": CAL}))
    await asyncio.sleep(0.4)
    for fid, v in (("sw-response", "0"), ("sw-units", "dbv")):
        await cdp.js(set_js(fid, v))
        await asyncio.sleep(0.3)
    await cdp.js("document.getElementById('sw-auto-gear').click()")
    await asyncio.sleep(0.3)
    t = json.loads(await cdp.js("JSON.stringify(['target', 'start'].map(n => [document.getElementById("
                                "'sw-auto-' + n + '-label').textContent, document.getElementById('sw-auto-' + n).value]))"))
    check("Sweeps, Units on dBV: the target in dBV (-1 dBFS as -4.01), the start level in dBFS",
          t == [["Target (dBV)", "-4.01"], ["Start level (dBFS)", "-15.5"]], json.dumps(t))
    del received[:]
    await cdp.js(set_js("sw-auto-target", "-10"))
    await asyncio.sleep(0.6)
    want = -10 - 20 * math.log10(1 / math.sqrt(2))  # Eq. 570 with Eq. 76's offset
    sent = None
    for m in reversed([m for m in received if m.get("type") == "sweep"]):
        s = m.get("settings", m)
        if isinstance(s, dict) and isinstance(s.get("auto_level"), dict):
            sent = s["auto_level"].get("target_dbfs")
            break
    check(f"  -10 dBV sent as {want:.4f} dBFS", isinstance(sent, (int, float)) and abs(sent - want) < 1e-9, repr(sent))
    await picture(cdp, ["sw-auto-dialog"], args.pictures / "auto_level_sw_units.png")
    await cdp.js(set_js("sw-auto-target", "-1"))
    await cdp.js(set_js("sw-units", "fs"))
    await cdp.js("document.getElementById('sw-auto-close').click()")


async def run(args, received, live):'''

EDITS = [
    ('''
    del received[:]
    await cdp.js(set_js("fra-auto-target", "-10"))''', FRA_START),
    ("\n\nasync def run(args, received, live):", SWEEPS_FN),
    ("""                await target_units(cdp, args, live, received)""",
     """                await target_units(cdp, args, live, received)
            if route == "/sweeps":
                await sweeps_units(cdp, args, live, received)"""),
    ("""list on dBV, the target shown in dBV and sent in dBFS, back in dBFS with the reference input 2 held. Each page's""",
     """list on dBV, the target shown in dBV and sent in dBFS, back in dBFS with the reference input 2 held, the start level
in dBV and the stimulus ceiling in dBFS; on the Sweeps page the target in dBV and sent in dBFS, the start level in
dBFS (Section 173.4). Each page's"""),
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

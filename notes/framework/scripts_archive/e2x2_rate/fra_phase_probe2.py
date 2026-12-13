"""Probe 2: the full loopback page check, with the FRA page's received results recorded (a hook installed when the
FRA method is chosen) and, before the FRA screenshot, the phase the page holds and plots."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "frontend" / "checks"))
sys.argv = [sys.argv[0]] + sys.argv[2:]
import loopback_page_check as lpc  # noqa: E402

HOOK = """(function () {
  window.__res = [];
  const orig = showResult;
  showResult = function (d) {
    window.__res.push({t: performance.now(), run: d.run, partial: !!d.partial, origin: d.origin || '',
                       method: d.method || '', n: d.rows && d.rows[0] ? d.rows[0].length : -1,
                       offset: d.offset_frames, rate: d.sample_rate, ph: d.rows ? d.rows[2] : null});
    return orig(d);
  };
  return true;
})()"""

orig_choose = lpc.Page.choose
orig_shot = lpc.Page.shot


async def choose(self, select_id, value):
    if select_id == "fra-method":
        await self.js(HOOK)
        print("  [probe] hook installed")
    return await orig_choose(self, select_id, value)


async def shot(self, path):
    if "loopback_fra_" in str(path):
        info = json.loads(await self.js(
            "JSON.stringify({same: result === steppedResult, rows2: result.rows[2], f: result.rows[0], "
            "plotted: unwrapPhase(result.rows[2], -1), res: window.__res, "
            "wrap: null})"))
        print(f"  [probe] result === steppedResult {info['same']}, wrap {info['wrap']}, results received "
              f"{len(info['res'])}")
        for r in info["res"]:
            print(f"  [probe]   t {r['t']:.0f} run {r['run']} partial {r['partial']} origin '{r['origin']}' method "
                  f"'{r['method']}' n {r['n']} offset {r.get('offset')} rate {r.get('rate')}")
        last = info["res"][-1]["ph"] if info["res"] else []
        for k, fr in enumerate(info["f"]):
            print(f"  [probe]   {fr:9.1f} Hz  held {info['rows2'][k]:8.2f}  plotted {info['plotted'][k]:8.2f}  "
                  f"last received {last[k] if k < len(last) else float('nan'):8.2f}")
    return await orig_shot(self, path)


lpc.Page.choose = choose
lpc.Page.shot = shot
lpc.main()

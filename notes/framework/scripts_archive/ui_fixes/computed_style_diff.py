"""The computed style of every element of the ten pages, to show that a change of the stylesheets changes nothing that
is drawn (ui_audit.md, SHR-21: the rules that one page uses moved out of style.css). In a headless Edge against the
engine and the gateway (page_render_check.py's start-up, with its run() replaced), each page is loaded, its <details>
opened, and every element's computed style (all the properties getComputedStyle lists, in Edge's order), its class
attribute and its box (getBoundingClientRect, to 0.01 px) are written to a JSON file, keyed by the element's path
(tag, id and position among its parent's children, from <html> down). A few states that only the pointer brings are
dumped as well: the main page with a plot minimized, with one maximized and with the input controls' dialog open, and
the Generator page with a row's filter editor open. For each page it also lists the rules of each stylesheet that
match an element. Nothing is played with --silent:

    python notes/framework/scripts_archive/ui_fixes/computed_style_diff.py --silent --dump BASE.json
        [--port 8767] [--cdp-port 9333]

Two dumps are compared without starting anything; a third, taken like the first, names the values that differ from run
to run by nature (live readouts and the boxes they move), which the comparison then leaves out and counts:

    python notes/framework/scripts_archive/ui_fixes/computed_style_diff.py --diff BASE.json AFTER.json [--noise BASE2.json]

A value of an element that differs between BASE and BASE2 in any state of a page is left out in every state of that
page, since the live readouts differ from one state to the next as much as from one run to the next. The comparison
prints, per page and state, the elements compared and the differences found (a property, the class attribute or the
box of an element in both dumps; an element in one dump only), how many of them are inside <body> (what is drawn: a
new <link> in <head> is not) and how many are not geometry (the box, width, height, inline-size, block-size and the
origins that follow from them), each difference with both values, and for every rule that left style.css the pages
where it matched an element in the first dump.
"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "frontend" / "checks"))

PAGES = ["/", "/generator", "/lockin", "/fra", "/sweeps", "/impedance", "/meters", "/files", "/filters", "/calibration"]
SETTLE = 3.0  # seconds after a navigation before the dump, as select_fit.py waits

DUMP = """
(() => {
  const props = Array.from(getComputedStyle(document.documentElement));
  const ids = new Map(), styles = [], elements = {};
  const keyOf = el => {
    const parts = [];
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) {
      let k = e.tagName.toLowerCase();
      if (e.id) k += '#' + e.id;
      if (e.parentElement) k += ':' + (Array.prototype.indexOf.call(e.parentElement.children, e) + 1);
      parts.unshift(k);
    }
    return parts.join('>');
  };
  for (const el of document.querySelectorAll('*')) {
    const cs = getComputedStyle(el);
    const vals = props.map(p => cs.getPropertyValue(p));
    const s = JSON.stringify(vals);
    let id = ids.get(s);
    if (id === undefined) { id = styles.length; ids.set(s, id); styles.push(vals); }
    const r = el.getBoundingClientRect();
    elements[keyOf(el)] = [id, el.getAttribute('class') || '',
                           [r.x, r.y, r.width, r.height].map(v => Math.round(v * 100) / 100)];
  }
  const matched = {};
  const walk = (rules, name) => {
    for (const r of rules) {
      if (r.cssRules && !r.selectorText) { walk(r.cssRules, name); continue; }
      if (!r.selectorText) continue;
      let hit = false;
      try { hit = document.querySelector(r.selectorText) !== null; } catch (e) { hit = false; }
      if (hit) (matched[name] = matched[name] || []).push(r.selectorText);
    }
  };
  for (const sh of document.styleSheets) {
    const name = sh.href ? new URL(sh.href).pathname : 'inline';
    try { walk(sh.cssRules, name); } catch (e) { matched[name] = ['(not readable)']; }
  }
  return JSON.stringify({props, styles, elements, matched});
})()
"""


def take_arg(name, count=1):
    """Removes an option and its values from sys.argv (page_render_check's parser does not know it)."""
    if name not in sys.argv:
        return None
    i = sys.argv.index(name)
    vals = sys.argv[i + 1:i + 1 + count]
    del sys.argv[i:i + 1 + count]
    return vals


def expand(state):
    """{key: (style values as a dict, class, box)} of one page state's dump."""
    props, styles = state["props"], state["styles"]
    return {k: (dict(zip(props, styles[sid])), cls, box) for k, (sid, cls, box) in state["elements"].items()}


def differences(a, b):
    """[(key, what, value in a, value in b)] between two expanded states."""
    out = []
    for k in sorted(set(a) | set(b)):
        if k not in a or k not in b:
            out.append((k, "element", "present" if k in a else "absent", "present" if k in b else "absent"))
            continue
        (sa, ca, ba), (sb, cb, bb) = a[k], b[k]
        if ca != cb:
            out.append((k, "class", ca, cb))
        if ba != bb:
            out.append((k, "box", ba, bb))
        for p in sorted(set(sa) | set(sb)):
            if sa.get(p) != sb.get(p):
                out.append((k, p, sa.get(p), sb.get(p)))
    return out


GEOMETRY = {"box", "width", "height", "inline-size", "block-size", "transform-origin", "perspective-origin"}


def compare(base_path, after_path, noise_path=None):
    base = json.loads(Path(base_path).read_text(encoding="utf-8"))
    after = json.loads(Path(after_path).read_text(encoding="utf-8"))
    noise = json.loads(Path(noise_path).read_text(encoding="utf-8")) if noise_path else {}
    total = 0
    noisy_page = {}
    for page in base:
        if page in noise:
            for k, w, _, _ in differences(expand(base[page]), expand(noise[page])):
                noisy_page.setdefault(page.split("#")[0], set()).update({(k, w), (k, "*")} if w == "element" else {(k, w)})
    print(f"{'page and state':28s} {'elements':>9s} {'compared':>9s} {'noise left out':>15s} {'differences':>12s} "
          f"{'in <body>':>10s} {'not geometry':>13s}")
    for page in base:
        if page not in after:
            print(f"{page:28s} missing from {after_path}")
            total += 1
            continue
        a, b = expand(base[page]), expand(after[page])
        noisy = noisy_page.get(page.split("#")[0], set())
        found = differences(a, b)
        kept = [d for d in found if (d[0], d[1]) not in noisy and (d[0], "*") not in noisy]
        style_kept = sum(1 for d in kept if d[1] not in GEOMETRY)
        in_body = sum(1 for d in kept if d[0].startswith("html>body"))
        print(f"{page:28s} {len(a):9d} {len(set(a) & set(b)):9d} {len(found) - len(kept):15d} {len(kept):12d} "
              f"{in_body:10d} {style_kept:13d}")
        for k, what, va, vb in kept[:40]:
            print(f"    {k}\n        {what}: {va!r} -> {vb!r}")
        if len(kept) > 40:
            print(f"    ... {len(kept) - 40} more")
        total += len(kept)
    # the rules that left style.css: where they matched before
    moved = {}
    for page, st in base.items():
        before = set(st["matched"].get("/static/style.css", []))
        now = set(after.get(page, {}).get("matched", {}).get("/static/style.css", []))
        for sel in before - now:
            moved.setdefault(sel, set()).add(page.split("#")[0])
    print(f"\nrules of style.css matched in {base_path} but no longer in style.css in {after_path}, with the pages "
          "where they matched:")
    for sel, pages in sorted(moved.items(), key=lambda x: (sorted(x[1]), x[0])):
        print(f"  {', '.join(sorted(pages)):14s} {sel}")
        if len(pages) > 1:
            total += 1
            print("      ^ matched on more than one page")
    print(f"\n{total} differences" if total else "\nno differences")
    return 1 if total else 0


if "--diff" in sys.argv:
    files = take_arg("--diff", 2)
    noise_file = (take_arg("--noise") or [None])[0]
    sys.exit(compare(files[0], files[1], noise_file))

import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402

DUMP_FILE = (take_arg("--dump") or [None])[0]
if DUMP_FILE is None and __name__ == "__main__":
    sys.exit("give --dump FILE.json (or --diff A.json B.json)")


async def dump(cdp, out, name):
    out[name] = json.loads(await cdp.js(DUMP))
    print(f"  {name}: {len(out[name]['elements'])} elements, {len(out[name]['styles'])} distinct styles")


async def run(args, _out):
    out = {}
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
                page = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=256 * 1024 * 1024)
        cdp = prc.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for method in ("Runtime.enable", "Log.enable", "Page.enable"):
            await cdp.call(method)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        await prc.wait_for_page(http, f"http://127.0.0.1:{args.port}/")
        cap = "document.querySelector('.caption[data-panel=\"{}\"] button[data-act=\"{}\"]').click(); 1"
        for path in PAGES:
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}{path}")
            await asyncio.sleep(SETTLE)
            await cdp.js("document.querySelectorAll('details').forEach(d => { d.open = true; }); 1")
            await asyncio.sleep(0.5)
            await dump(cdp, out, path)
            if path == "/":
                await cdp.js(cap.format("spectrogram", "min"))
                await asyncio.sleep(0.5)
                await dump(cdp, out, "/#spectrogram-minimized")
                await cdp.js(cap.format("spectrogram", "min"))
                await cdp.js(cap.format("spectrum", "max"))
                await asyncio.sleep(0.5)
                await dump(cdp, out, "/#spectrum-maximized")
                await cdp.js(cap.format("spectrum", "max"))
                await cdp.js("document.getElementById('ic-dialog').show(); 1")
                await asyncio.sleep(0.5)
                await dump(cdp, out, "/#input-controls-dialog")
                await cdp.js("document.getElementById('ic-dialog').close(); 1")
            elif path == "/generator":
                await cdp.js("document.querySelector('#diagram .filter-box').click(); 1")
                await asyncio.sleep(1.0)
                await dump(cdp, out, "/generator#filter-editor")
                await cdp.js("GenFilter.close(); 1")
        prc.check("no JavaScript errors", not cdp.errors, "; ".join(cdp.errors[:5]))
        task.cancel()
        await ws.close()
    Path(DUMP_FILE).write_text(json.dumps(out), encoding="utf-8")
    print(f"  written {DUMP_FILE}")


prc.run = run
if __name__ == "__main__":
    sys.exit(prc.main())

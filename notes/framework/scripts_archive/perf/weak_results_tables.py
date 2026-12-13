"""The tables of performance_review.md, "The pages on weak computers", from the result folders that weak_nuc_runs.sh
(before) and weak_nuc_runs_after.sh (after) wrote: every page before and after, the main page's redraw caps and pixel
densities, the browser's trace by thread and event, and the clock sweeps; printed as markdown.

    python weak_results_tables.py <before folder> <after folder>"""
import json
import pathlib
import sys

before, after = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def browser(r):
    return sum(v["cpu_pct"] for v in r["browser"].values())


def script_ms(r):
    cp = r.get("cpu_profile") or {}
    return sum(v for k, v in cp.get("by_script", []) if k.endswith(".js"))


def program_ms(r):
    cp = r.get("cpu_profile") or {}
    return dict(cp.get("by_script", [])).get("(program)", float("nan"))


b, a = load(before / "all_pages.json"), load(after / "all_pages.json")
print("| Page | Main thread (%), before → after | Page scripts (ms/s), before → after | Browser's own work on the "
      "main thread (ms/s), before → after | Browser, all processes (%), before → after |")
print("|---|---|---|---|---|")
for path in b["pages"]:
    rb, ra = b["pages"][path], a["pages"][path]
    print(f"| `{path}` | {rb['main_busy_pct']:.1f} → {ra['main_busy_pct']:.1f} | {script_ms(rb):.1f} → {script_ms(ra):.1f} | "
          f"{program_ms(rb):.0f} → {program_ms(ra):.0f} | {browser(rb):.0f} → {browser(ra):.0f} |")
ab, aa = b["all_pages_at_once"], a["all_pages_at_once"]
print(f"| all {ab['pages']} pages at once | | | | {browser(ab):.0f} → {browser(aa):.0f} |")
print()

print("| Main page | Main thread (%) | Page scripts (ms/s) | Browser, all processes (%) | Received (kB/s) |")
print("|---|---|---|---|---|")
cases = [("before, as the data come", before / "all_pages.json"), ("after, as the data come", after / "all_pages.json"),
         ("after, at most 30 a second", after / "main_cap30.json"), ("after, at most 15 a second", after / "main_cap15.json"),
         ("after, density 2", after / "main_scale2.json"), ("after, density 2, low-power drawing", after / "main_scale2_low.json"),
         ("after, without the profiler's frame loop", after / "noframes_cap0.json"),
         ("after, at most 15, without the profiler's frame loop", after / "noframes_cap15.json")]
for name, p in cases:
    if not p.exists():
        continue
    r = load(p)["pages"]["/"]
    print(f"| {name} | {r['main_busy_pct']:.1f} | {script_ms(r):.1f} | {browser(r):.0f} | {r['rx_kB_per_s']:.0f} |")
print()

print("| Thread: event (ms/s of own time) | Before | After | After, at most 15 a second | After, without the frame loop "
      "| After, at most 15, without the frame loop |")
print("|---|---|---|---|---|---|")
traces = [load(before / "trace.json")["pages"]["/"]["trace"], load(after / "trace.json")["pages"]["/"]["trace"],
          load(after / "main_cap15_trace.json")["pages"]["/"]["trace"]]
for extra in ("noframes_cap0_trace.json", "noframes_cap15_trace.json"):
    p = after / extra
    traces.append(load(p)["pages"]["/"]["trace"] if p.exists() else {"events": [], "threads": []})
names = ["CrRendererMain: Commit", "VizCompositorThread: SoftwareRenderer::DoDrawQuad", "CrRendererMain: FunctionCall",
         "CrRendererMain: Paint"]
for n in names:
    vals = [dict(t["events"]).get(n) for t in traces]
    print(f"| {n} | " + " | ".join("-" if v is None else f"{v:.0f}" for v in vals) + " |")
for th in ("CrRendererMain", "VizCompositorThread", "Compositor", "ThreadPoolForegroundWorker"):
    vals = [dict(t["threads"]).get(th) for t in traces]
    print(f"| {th}, busy | " + " | ".join("-" if v is None else f"{v:.0f}" for v in vals) + " |")
print()

print("| Clock (MHz) | Main thread (%), before → after → after at most 15 | Browser (%), before → after → after at "
      "most 15 | Drawn frames (/s), before → after | Engine (%), before → after |")
print("|---|---|---|---|---|")
cb = {r["clock"]: r for r in load(before / "clocks" / "summary.json")}
ca = {r["clock"]: r for r in load(after / "clocks" / "summary.json")}
c15 = {r["clock"]: r for r in load(after / "clocks_cap15" / "summary.json")}
for mhz in ("4000", "2000", "1200", "800"):
    x, y, z = cb[mhz], ca[mhz], c15[mhz]
    print(f"| {mhz} | {x['main_busy_pct']:.1f} → {y['main_busy_pct']:.1f} → {z['main_busy_pct']:.1f} | "
          f"{x['browser_cpu_pct']:.0f} → {y['browser_cpu_pct']:.0f} → {z['browser_cpu_pct']:.0f} | "
          f"{x['drawn_per_s']:.1f} → {y['drawn_per_s']:.1f} | {x['engine_cpu_pct']:.1f} → {y['engine_cpu_pct']:.1f} |")

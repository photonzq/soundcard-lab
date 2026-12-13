"""Runs frontend/tools/perf_profile.py on the main page over a matrix of the gateway's passes per second (--fps) and the
scope's persistence pictures per second (--persist-rate), with the persistence off, at 32 traces and at infinite
length, and tabulates what the page receives and draws and what each part costs.

Each case is one profile of the main page (--pages main --no-all). With --local every case starts its own engine and
gateway on this computer (perf_profile.py --local). Against a gateway elsewhere (--url, --remote-cmd as for
perf_profile.py), --restart-cmd is run before each case whose rates differ from the case before: a shell command that
starts that computer's gateway again with the case's rates, written with {fps} and {rate} where they go, for example

    python frontend/tools/perf_matrix.py --local --out perf-matrix
    python frontend/tools/perf_matrix.py --url http://ADDRESS:8765 --remote-cmd "ssh USER@ADDRESS python3 -" --restart-cmd "ssh USER@ADDRESS 'pkill -INT -x gateway; sleep 2; (nohup gateway --host ADDRESS --fps {fps} --persist-rate {rate} > /tmp/gw.log 2>&1 < /dev/null &); sleep 2'" --out perf-matrix

The engine must run there already and keep running. The restart command is split as a POSIX shell would (single
quotes keep the remote command in one piece) and run without a shell, so that it reads the same on Windows, whose
shell would take the quotes, the redirections and the caret itself. Each profile's JSON goes to --out, the summary to
--out/summary.json, and a table to the console.

On Linux with --local, --clocks 4000 2000 1200 800 repeats the cases with every CPU's clock capped at each value in MHz
(perf_profile.py --clock, which sets full speed again after each run), the page's cost against the processor's speed;
--cpus, --cpu-profile, --cpu-throttle and --set are handed to perf_profile.py as they are (--set main:hdr-redraw=15:
the plots redrawn at most 15 times a second, display.js).

    python frontend/tools/perf_matrix.py --local --only fps30_off --clocks 4000 2000 1200 800 --cpu-profile --out perf-clocks"""
import argparse
import json
import shlex
import subprocess
import sys
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent

# (gateway passes per second, persistence setting, persistence pictures per second at most)
CASES = [
    (30, "off", 10), (30, "records:32", 10), (30, "records:32", 20), (30, "records:32", 30),
    (30, "infinite:0", 10), (30, "infinite:0", 30),
    (60, "off", 10), (60, "records:32", 10), (60, "records:32", 30), (60, "records:32", 60),
    (60, "infinite:0", 30), (60, "infinite:0", 60),
    (120, "off", 10), (120, "records:32", 60), (120, "records:32", 100),
]


def case_name(fps, persist, rate):
    return f"fps{fps}_{persist.replace(':', '')}" + ("" if persist == "off" else f"_rate{rate}")


def metrics(res):
    r = res["pages"]["/"]
    rx = r["rx"]
    sg = (rx.get("bin spectrogram") or {}).get("intervals") or {}
    pe = rx.get("bin persistence") or {}
    srv = r.get("server") or {}
    return {
        "drawn_per_s": r["draw_frames_per_s"],
        "rx_kB_per_s": r["rx_kB_per_s"],
        "scope_per_s": (rx.get("bin scope") or {}).get("per_s", 0.0),
        "pictures_per_s": pe.get("per_s", 0.0),
        "picture_kB": pe.get("avg_bytes", 0.0) / 1000.0,
        "spectrogram_sd_ms": sg.get("sd_ms"),
        "spectrogram_max_ms": sg.get("max_ms"),
        "main_busy_pct": r["main_busy_pct"],
        "browser_cpu_pct": sum(v["cpu_pct"] for v in r["browser"].values()),
        "engine_cpu_pct": (srv.get("engine") or {}).get("cpu_pct"),
        "gateway_cpu_pct": (srv.get("gateway") or {}).get("cpu_pct"),
    }


def fmt(v, d=1):
    return "-" if v is None else f"{v:.{d}f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--url", default=None)
    ap.add_argument("--remote-cmd", default=None)
    ap.add_argument("--restart-cmd", default=None, help="with --url: restarts the gateway there, {fps} and {rate} filled")
    ap.add_argument("--seconds", type=float, default=15.0)
    ap.add_argument("--only", nargs="*", default=None, help="run only the cases with these names")
    ap.add_argument("--clocks", nargs="*", default=None, metavar="MHZ",
                    help="Linux, --local: repeat the cases with every CPU's clock capped at each value")
    ap.add_argument("--cpus", default=None, help="handed to perf_profile.py --cpus (a taskset list)")
    ap.add_argument("--cpu-profile", action="store_true", help="handed to perf_profile.py")
    ap.add_argument("--cpu-throttle", type=float, default=None, help="handed to perf_profile.py")
    ap.add_argument("--set", action="append", default=[], metavar="PAGE:ID=VALUE",
                    help="handed to perf_profile.py (repeatable), e.g. main:hdr-redraw=15")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    if not args.local and not args.url:
        ap.error("give --local or --url")
    if args.clocks and not args.local:
        ap.error("--clocks caps this computer's clock: use it with --local")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    summary, last_rates = [], None
    runs = [(c, case) for c in (args.clocks or [None]) for case in CASES]
    for clock, (fps, persist, rate) in runs:
        name = case_name(fps, persist, rate)
        if args.only and name not in args.only:
            continue
        if clock:
            name += f"_clock{clock}"
        if args.url and args.restart_cmd and (fps, rate) != last_rates:
            subprocess.run(shlex.split(args.restart_cmd.format(fps=fps, rate=rate)), check=True)
            last_rates = (fps, rate)
            time.sleep(1.0)
        cmd = [sys.executable, str(TOOLS / "perf_profile.py"), "--fps", str(fps), "--persist-rate", str(rate),
               "--pages", "main", "--no-all", "--rtt", "5", "--seconds", str(args.seconds),
               "--json", str(out / f"{name}.json")]
        cmd += ["--local"] if args.local else ["--url", args.url] + (["--remote-cmd", args.remote_cmd] if args.remote_cmd else [])
        if persist != "off":
            cmd += ["--set", f"main:persist={persist}"]
        if clock:
            cmd += ["--clock", str(clock)]
        if args.cpus:
            cmd += ["--cpus", args.cpus]
        if args.cpu_profile:
            cmd += ["--cpu-profile"]
        if args.cpu_throttle:
            cmd += ["--cpu-throttle", str(args.cpu_throttle)]
        for s in args.set:
            cmd += ["--set", s]
        print(f"== {name}", flush=True)
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode != 0 or not (out / f"{name}.json").exists():
            print(p.stdout[-2000:], p.stderr[-2000:])
            summary.append({"case": name, "fps": fps, "persist": persist, "rate": rate, "clock": clock,
                            "error": p.returncode})
            continue
        m = metrics(json.loads((out / f"{name}.json").read_text(encoding="utf-8")))
        summary.append({"case": name, "fps": fps, "persist": persist, "rate": rate, "clock": clock, **m})
        print(f"   drawn {m['drawn_per_s']:.1f}/s, scope {m['scope_per_s']:.1f}/s, pictures {m['pictures_per_s']:.1f}/s "
              f"x {m['picture_kB']:.1f} kB, rx {m['rx_kB_per_s']:.0f} kB/s, main {m['main_busy_pct']:.1f} %, browser "
              f"{m['browser_cpu_pct']:.0f} %, engine {fmt(m['engine_cpu_pct'])} %, gateway {fmt(m['gateway_cpu_pct'])} %",
              flush=True)
        (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print()
    print("| Clock (MHz) | --fps | Persistence | --persist-rate | Drawn /s | Scope /s | Pictures /s | Picture kB | "
          "Received kB/s | Spectrogram sd, max (ms) | Main thread % | Browser % | Engine % | Gateway % |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in summary:
        clock = s.get("clock") or "full"
        if "error" in s:
            print(f"| {clock} | {s['fps']} | {s['persist']} | {s['rate']} | failed ({s['error']}) |")
            continue
        print(f"| {clock} | {s['fps']} | {s['persist']} | {'-' if s['persist'] == 'off' else s['rate']} | "
              f"{s['drawn_per_s']:.1f} | "
              f"{s['scope_per_s']:.1f} | {s['pictures_per_s']:.1f} | {s['picture_kB']:.1f} | {s['rx_kB_per_s']:.0f} | "
              f"{fmt(s['spectrogram_sd_ms'])}, {fmt(s['spectrogram_max_ms'], 0)} | {s['main_busy_pct']:.1f} | "
              f"{s['browser_cpu_pct']:.0f} | {fmt(s['engine_cpu_pct'])} | {fmt(s['gateway_cpu_pct'])} |")


if __name__ == "__main__":
    main()

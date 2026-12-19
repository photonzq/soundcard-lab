"""Print the structure of slip-test results files (JSON lines, one opening per line), for a first look.

For each file: the number of lines, the lines with a truthy "failed" field, the set of top-level keys, and per
opening its start time, recorded span (recorded_from_s, recorded_s), and every entry of "slips" (time, frames,
inputs, zero_frames), with the exact-zero runs of each input channel.

    python stats_explore.py FILE [FILE ...] [--brief]

--brief prints only the per-file summary, not the per-opening lines.
"""
import json
import sys
from pathlib import Path


def main():
    files = [a for a in sys.argv[1:] if not a.startswith("--")]
    brief = "--brief" in sys.argv
    for f in files:
        lines = [ln for ln in Path(f).read_text(encoding="utf-8").splitlines() if ln.strip()]
        recs = [json.loads(ln) for ln in lines]
        failed = [r for r in recs if r.get("failed")]
        has_failed_key = [r for r in recs if "failed" in r]
        keys = set()
        for r in recs:
            keys |= set(r.keys())
        print(f"=== {Path(f).name}: {len(recs)} lines, {len(failed)} with truthy 'failed', "
              f"{len(has_failed_key)} with a 'failed' key")
        print("  keys:", sorted(keys))
        for r in has_failed_key:
            print("  failed record:", {k: r.get(k) for k in ("opening", "started", "failed")})
        if brief:
            continue
        for r in recs:
            if r.get("failed"):
                continue
            print(f"  opening {r.get('opening')} {r.get('started')} from {r.get('recorded_from_s')} "
                  f"for {r.get('recorded_s')} s (seconds {r.get('seconds')}), label '{r.get('label')}'")
            for s in r.get("slips", []):
                print(f"     slip t={s['t_s']:.4f} frames={s['frames']} packets={s.get('packets')} "
                      f"inputs={s['inputs']} zero_frames={s.get('zero_frames')}")
            for ch, c in r.get("channels", {}).items():
                if ch.startswith("input") and c.get("zero_runs"):
                    print(f"     {ch} zero runs: {c['zero_runs']}")


if __name__ == "__main__":
    main()

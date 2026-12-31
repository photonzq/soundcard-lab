"""The numbers of framework_plan.md, Section 180 (Table 412 and the text): how far apart the Time response's points lie
today and four times as finely, for the cases of the table.

For a sampled source (the gateway's inverse transform, or the newest impulse as the page cuts it) the window runs from
pre = min(5, 0.1 span) ms before t = 0 to span ms after it (drawTimeResponse in frontend/web/fra.js); at a rate fs it
holds total = round(pre fs) + round(span fs) + 1 samples, of which every stride-th is sent, stride = ceil(total / cap)
when total > cap, else 1 (fra_time_from_response in gateway/src/fra_calc.cpp, timeDirectFromImpulse in fra.js; cap
4096 today). Four times as finely, the rate is 4 fs and the cap 4 * 4096 (Section 180.2). A curve fit's model is
evaluated at n points spread evenly over the window (the page asks for 1000 today), so its spacing is the window's
length over n - 1. The Span choices are read from frontend/web/fra.html (the select fra-time-span). With a result
JSON (a stepped sine's, as fig_time_interp.py reads it), it also gives the size of the reply's two arrays written as
JSON numbers in Python's shortest round-trip form, the form yyjson writes, today and four times as finely.

Usage: python time_interp_numbers.py <repository root> [<result json>]
"""
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fig_time_interp import llround, time_response  # noqa: E402


def sampled(fs, span_ms, over=1, cap=4096):
    """The window's samples, the stride, the points sent and their spacing in microseconds."""
    pre_ms = min(5.0, 0.1 * span_ms)
    rate = over * fs
    total = llround(pre_ms * rate / 1000.0) + max(1, llround(span_ms * rate / 1000.0)) + 1
    cap_long = cap * over
    stride = -(-total // cap_long) if total > cap_long else 1
    return total, stride, -(-total // stride), stride * 1e6 / rate


def main():
    root = Path(sys.argv[1])
    html = (root / "frontend" / "web" / "fra.html").read_text(encoding="utf-8")
    at = html.find('id="fra-time-span"')
    spans = [float(v) for v in re.findall(r'<option value="([0-9.]+)"', html[at:at + 1500])]
    print(f"Span choices (fra.html): {spans}")
    print("| Curve | Rate (kHz) | Span (ms) | Window (samples) | Sent today | Spacing today (us) | Sent four times |"
          " Spacing four times (us) |")
    cases = [("inverse transform", 48000, 50), ("inverse transform", 96000, 50), ("inverse transform", 192000, 50),
             ("inverse transform", 48000, 500), ("inverse transform", 192000, 5), ("newest impulse", 48000, 50)]
    for name, fs, span in cases:
        t1, s1, n1, d1 = sampled(fs, span)
        t4, s4, n4, d4 = sampled(fs, span, over=4)
        print(f"| {name} | {fs / 1000:g} | {span:g} | {t1} | {n1} (stride {s1}) | {d1:.3f} | {n4} (stride {s4}) |"
              f" {d4:.3f} |")
    window_ms = 5.0 + 50.0
    for n in (1000, 4000):
        print(f"fit at {n} points over {window_ms:g} ms: {window_ms / (n - 1) * 1000:.3f} us apart")
    t4, s4, n4, d4 = sampled(48000, 50, over=4)
    print(f"fit as the measured curve at 48 kHz: {n4} points, {window_ms / (n4 - 1) * 1000:.3f} us apart")
    for span in spans:  # every Span choice at 48 kHz: the stride today and four times as finely
        a, b = sampled(48000, span), sampled(48000, span, over=4)
        print(f"  span {span:g} ms at 48 kHz: today {a[2]} points, {a[3]:.3f} us; four times {b[2]} points,"
              f" {b[3]:.3f} us")
    if len(sys.argv) > 2:
        data = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        rows = data["rows"]
        deg = data.get("unwrapped_phase_deg") or rows[2]
        for over in (1, 4):
            r = time_response(rows[0], rows[1], deg, data.get("sample_rate") or 48000.0, over=over)
            size = sum(len(json.dumps([float(v) for v in r[key]], separators=(",", ":")))
                       for key in ("impulse", "step"))
            print(f"result's reply, over {over}: {len(r['impulse'])} points, impulse and step arrays {size} bytes"
                  f" ({size / 2 / len(r['impulse']):.1f} bytes a number with its comma)")
    print(f"largest reply four times as finely: {4 * 4096} points per array")
    _ = math  # math is used by llround's module; kept for the formulas above


if __name__ == "__main__":
    main()

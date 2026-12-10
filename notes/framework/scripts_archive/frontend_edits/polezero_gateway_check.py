"""frontend/checks/genfilter_check.py: the poles and zeros for the editor's map (framework_plan.md, Section 32.6), as a
ninth part, and the roots in the gateway's genfilter_view.

    python polezero_gateway_check.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
p = root / "frontend" / "checks" / "genfilter_check.py"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


rep("""     free; the state's rows, added and engine_slots.
\"\"\"""", """     free; the state's rows, added and engine_slots.
  9. The poles and zeros for the editor's map (framework_plan.md, Section 32.6): the serial sections' roots against
     SciPy's sos2zpk, each with its block; the step-invariant Bessel's poles alone, which map by s = fs ln z (Eq. 99)
     exactly onto the analog Bessel's; the FIR's zeros counted; a Butterworth high-pass's pole pairs at its corner with
     the Q of its analog prototype, and a notch's Q; and the roots in the gateway's view.
\"\"\"""")

rep("""def main():
    warnings.simplefilter("ignore")""", '''def part9():
    print("9. the poles and zeros for the editor's map")
    fs = 48000.0
    blocks = [{"kind": "highpass", "type": "butterworth", "order": 4, "corner_hz": 20.0},
              {"kind": "notch", "freq_hz": 50.0, "q": 30.0},
              {"kind": "peaking", "freq_hz": 1000.0, "q": 2.0, "gain_db": 6.0},
              {"kind": "lowpass", "type": "bessel_step", "order": 4, "corner_hz": 5000.0},
              {"kind": "response", "points": [[20.0, 0.0], [20000.0, -6.0]], "taps": 255}]
    d = GF.design(blocks, fs)
    r = GF.roots(d)
    z_ref, p_ref, _ = signal.sos2zpk(d["sos"])
    pz = np.array([complex(a, b) for a, b, _ in r["poles"] if _ != 3])
    zz = np.array([complex(a, b) for a, b, _ in r["zeros"]])
    key = lambda c: (round(c.real, 9), round(c.imag, 9))
    worst = max(min(abs(x - y) for y in p_ref) for x in pz)
    check("serial sections' poles against sos2zpk (largest distance in z)", worst, 0.0, 1e-9)
    check("  as many as sos2zpk gives", len(pz), len(p_ref), 0)
    # sos2zpk gives every section two zeros; a first-order section (none here) would add one at z = 0
    worst = max(min(abs(x - y) for y in z_ref) for x in zz)
    check("serial sections' zeros against sos2zpk (largest distance in z)", worst, 0.0, 1e-9)
    check("  as many", len(zz), len(z_ref), 0)
    owners = sorted({b for _, _, b in r["poles"]})
    check_true("each root carries its block (0 to 3; the FIR, block 4, has none listed)", owners == [0, 1, 2, 3],
               str(owners))
    par = [complex(a, b) for a, b, blk in r["poles"] if blk == 3]
    check("the step-invariant Bessel: its 4 poles, from the parallel group's denominators", len(par), 4, 0)
    check_true("  its zeros left out, and said so", r["parallel_zeros"] and not any(b == 3 for _, _, b in r["zeros"]))
    # Its poles are exp(p T) of the analog Bessel's poles p (input_filter.step_invariant_bessel), so s = fs ln z gives
    # p back: the analog poles, of the corner the design chose, have Q 0.5219 and 0.8055 (order 4, norm "mag").
    _, pa, _ = signal.bessel(4, 1.0, btype="lowpass", analog=True, norm="mag", output="zpk")
    qa = sorted({round(abs(x) / (-2 * x.real), 9) for x in pa})
    entry = next(b for b in r["blocks"] if b["block"] == 3)
    qs = sorted(e["q"] for e in entry["poles"])
    check("  Q of its first pole pair against the analog Bessel's", qs[0], qa[0], 1e-9)
    check("  Q of its second pole pair against the analog Bessel's", qs[1], qa[1], 1e-9)
    check("the FIR's zeros counted, not listed (L - 1)", r["fir_zeros"], 254, 0)
    hp = next(b for b in r["blocks"] if b["block"] == 0)
    q_bw = sorted(1.0 / (2.0 * math.sin((2 * k + 1) * math.pi / 8)) for k in range(2))
    check("high-pass: the pole pairs' natural frequency, the corner (largest error, Hz)",
          max(abs(e["f"] - 20.0) for e in hp["poles"]), 0.0, 2e-3)
    check("high-pass: Q of the first pair against the analog Butterworth's 1 / (2 sin(pi/8))",
          sorted(e["q"] for e in hp["poles"])[1], q_bw[1], 2e-3)
    check("high-pass: Q of the second pair against 1 / (2 sin(3 pi/8))", sorted(e["q"] for e in hp["poles"])[0],
          q_bw[0], 2e-3)
    check_true("high-pass: four zeros at 0 Hz, real, counted as one entry",
               len(hp["zeros"]) == 1 and hp["zeros"][0]["n"] == 4 and hp["zeros"][0]["f"] < 1e-6 and
               hp["zeros"][0]["real"], str(hp["zeros"]))
    nt = next(b for b in r["blocks"] if b["block"] == 1)
    check("notch: its poles' Q against the block's (the bilinear transform keeps it to within 1e-3)",
          nt["poles"][0]["q"], 30.0, 1e-3)
    check("notch: its zero on the frequency axis at 50 Hz (Hz)", nt["zeros"][0]["f"], 50.0, 1e-9)
    check_true("notch: the zero has no Q (on the axis)", nt["zeros"][0]["q"] is None)
    pk = next(b for b in r["blocks"] if b["block"] == 2)
    A = 10 ** (6.0 / 40)
    check("peaking +6 dB: its poles' Q, Q A with A = 10^(G/40) (plan, Eq. 98's Q_p)", pk["poles"][0]["q"], 2.0 * A,
          2e-3 * 2.0 * A)
    json.dumps(r, allow_nan=False)
    check_true("the roots go into JSON without NaN or infinity")


def main():
    warnings.simplefilter("ignore")''')
rep("""    part6()
    asyncio.run(gateway_checks())""", """    part6()
    part9()
    asyncio.run(gateway_checks())""")
rep("""    check("  plot points", len(v["f"]), GF.PLOT_POINTS, 0)
    check("  grid from 10 Hz (Hz)", v["f"][0], 10.0, 1e-9)""", """    check("  plot points", len(v["f"]), GF.PLOT_POINTS, 0)
    check_true("  the roots for the map: poles, zeros, the FIR's zeros counted, the blocks' roots",
               "roots" in v and all(k in v["roots"] for k in ("poles", "zeros", "fir_zeros", "parallel_zeros", "blocks"))
               and len(v["roots"]["poles"]) == sum(1 for s_ in v["roots"]["blocks"] for e in s_["poles"]
                                                   for _ in range(e["n"] * (1 if e["real"] else 2))))
    check("  grid from 10 Hz (Hz)", v["f"][0], 10.0, 1e-9)""")
# Two corrections made after the first run: the peaking section's Q within the bilinear transform's warping at
# 1 kHz, (pi f0 / fs)^2 = 0.4 %, and the JSON check given its result.
rep('''    check("peaking +6 dB: its poles' Q, Q A with A = 10^(G/40) (plan, Eq. 98's Q_p)", pk["poles"][0]["q"], 2.0 * A,
          2e-3 * 2.0 * A)''', '''    # the bilinear transform warps a section at 1 kHz by about (pi f0 / fs)^2 = 0.4 %, so its Q is within 0.6 % of Q A
    check("peaking +6 dB: its poles' Q, Q A with A = 10^(G/40) (plan, Eq. 98's Q_p)", pk["poles"][0]["q"], 2.0 * A,
          6e-3 * 2.0 * A)''')
rep('''    json.dumps(r, allow_nan=False)
    check_true("the roots go into JSON without NaN or infinity")''', '''    try:
        json.dumps(r, allow_nan=False)
        finite = True
    except ValueError:
        finite = False
    check_true("the roots go into JSON without NaN or infinity", finite)''')
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")

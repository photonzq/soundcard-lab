"""Plan Section 111.15 brought to the user's way (b) and the page's Refine, and Section 111.16 placed: the E2x2's analog
loop measured and fitted live (pzfit_loopback_live.py, pzfit_loopback_refit.py, pzfit_loopback_merge.py), with Table
286 built from the saved requests and replies, Eqs. 467 and 468 and Figure 358 (fig_pzfit_loopback.py). Table 285 is
rebuilt from the release check's record (research_records/pz_fit/pzfit_check_release_windows.txt), with three Refine
rows. Keeps section111.md equal to the plan's Section 111 and writes the archive README's rows. Refuses unless the
plan's highest equation, table and figure are 466, 285 and 357.

Run:  python notes_pzfit_loopback.py
"""
import json
import re
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
PLAN = FW / "framework_plan.md"
SECTION = HERE / "section111.md"
README = FW / "scripts_archive" / "README.md"
RECORD = FW / "research_records" / "pz_fit" / "pzfit_check_release_windows.txt"
LOCAL = FW / "research_records" / "pz_fit" / "local"
WIDTH = 120


def wrap(text, first="", cont=""):
    """Fill to WIDTH characters, never breaking inside inline math or code."""
    tokens, cur, math, code = [], "", False, False
    for c in text:
        if c == "`" and not math:
            code = not code
        elif c == "$" and not code:
            math = not math
        if c == " " and not math and not code:
            if cur:
                tokens.append(cur)
            cur = ""
        else:
            cur += c
    if cur:
        tokens.append(cur)
    lines, line, prefix = [], "", first
    for t in tokens:
        if not line:
            line = prefix + t
        elif len(line) + 1 + len(t) <= WIDTH:
            line += " " + t
        else:
            lines.append(line)
            prefix = cont
            line = prefix + t
    lines.append(line)
    return "\n".join(lines)


def edit_block(blocks, anchor, edits):
    hits = [i for i, b in enumerate(blocks) if anchor in " ".join(b.split("\n"))]
    assert len(hits) == 1, (anchor, len(hits))
    i = hits[0]
    flat = " ".join(blocks[i].split("\n"))
    for old, new in edits:
        assert flat.count(old) == 1, (anchor, old[:70], flat.count(old))
        flat = flat.replace(old, new)
    blocks[i] = wrap(flat)


def sci(v, digits=2):
    if v == 0:
        return "0"
    e = int(np.floor(np.log10(abs(v))))
    c = v / 10 ** e
    if round(c, digits - 1) >= 10:
        c, e = c / 10, e + 1
    return f"${c:.{digits - 1}f} \\times 10^{{{e}}}$"


# ---- Table 285 from the record -------------------------------------------------------------------------------------
def table285():
    rec = RECORD.read_text(encoding="utf-8").splitlines()
    fits, order = {}, []
    for line in rec:
        m = re.match(r"ok   fit, (.+?), outcome: value (\w+),", line)
        if m:
            order.append(m.group(1))
            fits[m.group(1)] = {"outcome": m.group(2)}
            continue
        for key, pat in (("made", r"the fits made: value (.*?), reference"), ("poles", r"free poles: value (\d+),"),
                         ("zeros", r"free zeros: value (\d+),"), ("cancelled", r"poles cancelled: value (\d+),"),
                         ("chi", r"chi2/nu: value ([^,]+),"),
                         ("diff", r"the fitted response against Python's, largest difference over the noise: "
                                  r"value ([^,]+),")):
            m = re.match(r"ok   fit, (.+?), " + pat, line)
            if m and m.group(1) in fits:
                fits[m.group(1)][key] = m.group(2)
        m = re.match(r"info fit, (.+?): (\d+) ms \(Python (\d+) ms\)", line)
        if m and m.group(1) in fits:
            fits[m.group(1)]["ms"], fits[m.group(1)]["py"] = m.group(2), m.group(3)
    words = {"good": "Good", "fixed": "Fixed Order", "refined": "Refined", "bounds": "Closest within the bounds"}
    rows = ["| Response and setting | Outcome | Fits | Poles / zeros | Cancelled | $\\chi^2_\\nu$ | Response difference "
            "| Gateway | Python |", "|---|---|---|---|---|---|---|---|---|"]
    for name in order:
        f = fits[name]
        label = "A" if name == "A, delay entered" else name
        chi = "–" if f.get("chi", "nan") == "nan" else f"{float(f['chi']):.4f}"
        diff = sci(float(f["diff"]))
        if name.startswith("A, no SNR"):
            diff += " of $\\lvert H \\rvert / 1000$"
        rows.append(f"| {label} | {words[f['outcome']]} | {f['made'].count('(')} | {f['poles']} / {f['zeros']} | "
                    f"{f['cancelled']} | {chi} | {diff} | {f['ms']} ms | {f['py']} ms |")
    print(f"Table 285: {len(order)} rows from the record")
    return "\n".join(rows), fits


# ---- Table 286 from the saved replies ------------------------------------------------------------------------------
def expand(lst):
    out = []
    for re_, im in lst:
        out += [complex(re_, abs(im)), complex(re_, -abs(im))] if im else [complex(re_, 0.0)]
    return out


def deviation(req, rep):
    f = np.array(req["f"], float)
    h = np.array(req["re"], float) + 1j * np.array(req["im"], float)
    s = 1j * f
    m = rep["gain"] * np.exp(-2j * np.pi * f * rep["delay"])
    for z in expand(rep["zeros"]):
        m = m * (s - z)
    for p in expand(rep["poles"]):
        m = m / (s - p)
    inside = (f >= rep["f_lo"] * (1 - 1e-6)) & (f <= rep["f_hi"] * (1 + 1e-6))
    dg = 20 * np.log10(np.abs(m[inside]) / np.abs(h[inside]))
    dp = np.degrees(np.angle(m[inside] / h[inside]))
    return float(np.max(np.abs(dg))), float(np.max(np.abs(dp)))


def low_poles(rep):
    out = []
    for re_, im in sorted(rep["poles"], key=lambda r: abs(complex(*r))):
        r = abs(complex(re_, im))
        if r >= 5.0 or re_ >= 0:
            continue
        out.append(f"{-re_:.3f}" if im == 0 else f"{r:.2f} (pair, $Q$ {r / (2 * abs(re_)):.2f})")
    return ", ".join(out)


T286 = [
    ("First session, 2 Hz to 95 kHz", "Max Order, floor 0 (in the gateway)", "loopback_o1i1_fit1"),
    ("First session, 2 Hz to 95 kHz", "Max Order, floor 0, no delay (in the gateway)", "loopback_o1i1_fit2"),
    ("First session, to 50 kHz", "Max Order, floor 0", "refit_max_50k_delay"),
    ("Merged, 0.5 Hz to 50 kHz", "Max Order, floor 0", "merged_m_max_50k"),
    ("Merged, 0.5 Hz to 50 kHz", "Max Order, floor $10^{-3}$", "merged_m_max_50k_fl3"),
    ("Merged, 0.5 Hz to 86 kHz", "Max Order, floor $10^{-3}$", "merged_m_max_86k_fl3"),
    ("Merged, all points", "Max Order, floor $10^{-3}$", "merged_m_max_all_fl3"),
    ("Merged, 0.5 Hz to 50 kHz", "Max Order, floor $10^{-2}$", "merged_m_max_50k_fl2"),
    ("Merged, 0.5 Hz to 1 kHz", "Fixed Order 3/0, three zeros fixed at 0 Hz, floor 0", "merged_m_fixed_3_0o_1k"),
    ("Merged, 0.5 Hz to 1 kHz", "Fixed Order 3/3, floor $10^{-3}$", "merged_m_fixed_3_3_1k_fl3"),
    ("Merged, 0.5 Hz to 1 kHz", "Fixed Order 4/0, four zeros fixed at 0 Hz, floor $10^{-3}$",
     "merged_m_fixed_4_0o4_1k_fl3"),
    ("Merged, 0.5 Hz to 50 kHz", "Max Order, floor $10^{-3}$, four zeros fixed at 0 Hz", "merged_m_max_50k_fl3_o4"),
    ("Merged, all points", "Max Order, floor $10^{-3}$, four zeros fixed at 0 Hz", "merged_m_max_all_fl3_o4"),
]


def table286():
    words = {"good": "Good", "fixed": "Fixed Order", "bounds": "Closest within the bounds"}
    rows = ["| Data | Setting | Outcome | Fits | Poles / zeros free | $\\chi^2_\\nu$ | Largest deviation | "
            "Poles below 5 Hz |", "|---|---|---|---|---|---|---|---|"]
    delays = []
    for data, setting, stem in T286:
        req = json.loads((LOCAL / f"{stem}_request.json").read_text(encoding="utf-8"))
        rep = json.loads((LOCAL / f"{stem}_reply.json").read_text(encoding="utf-8"))
        dg, dp = deviation(req, rep)
        delays.append(rep["delay"] * 192000.0)
        rows.append(f"| {data} | {setting} | {words[rep['why']]} | {len(rep['steps'])} | {rep['free_poles']} / "
                    f"{rep['free_zeros']} | {rep['chi2_nu']:.3g} | {dg:.4f} dB, {dp:.3f}° | {low_poles(rep)} |")
    print(f"Table 286: {len(T286)} rows; fitted delays from {min(delays):+.4f} to {max(delays):+.4f} frames")
    return "\n".join(rows)


# ---- the new and changed text ---------------------------------------------------------------------------------------
GATEWAY_OLD = ("A fit whose reweighted start is not good is refined a second time from the largest peak, and the better "
               "of the two is kept.")
GATEWAY_NEW = ("The fit that ends Max Order's climb without a good fit, and a fit of Fixed Order, are refined a second "
               "time from the largest peak when their reweighted start is not good, and the better of the two is kept "
               "(way (b) below); the climb's other fits and the zeros' reduction keep the reweighted start alone. A "
               "Refine (below) runs the refinement alone, from roots the page gives, at their orders, with no "
               "reweighted fit, no climb and no second start.")
JAC_OLD = "With it the climb of response E takes 5.3 s in the gateway rather than 8.4 s with forward differences,"
JAC_NEW = ("With it the climb of response E took 5.3 s in the gateway rather than 8.4 s with forward differences, both "
           "with the second start at every fit (way (a) below),")
AGREE_EDITS = [
    ("and the whole fit for fourteen settings.", "and the whole fit for fourteen settings and three Refines."),
    ("In release on Windows 0 of 275 checks failed", "In release on Windows 0 of 324 checks failed"),
    ("which leaves out the twenty-pole climb, 0 of 237,", "which leaves out the twenty-pole climb, 0 of 310,"),
    ("for release, 0 of 275, where", "for release, 0 of 324, where"),
    ("the climb of E takes 6.2 s on that computer.", "the climb of E takes 3.7 s on that computer."),
]
CAPTION_OLD = ("*Table 285. The fit as built against the Python reference on responses A to E (Section 111.3): the "
               "outcome,")
CAPTION_NEW = ("*Table 285. The fit as built against the Python reference on responses A to E (Section 111.3), with the "
               "second start of way (b) below, and three Refines: the outcome,")
TIME_EDITS = [
    ("A fit is cheap: each of A's fits in Table 285 takes at most 16 ms in the gateway, B's climb 0.6 s and C's 0.2 s. "
     "The twenty-pole climb of E takes 5.3 s, and Figure 356 shows where it goes. At every order below twenty the "
     "reweighted fit cannot be good, so the second start from the largest peak runs, and from that start,",
     "A fit is cheap: each of A's fits in Table 285 takes at most 11 ms in the gateway, B's climb 0.3 s and C's 0.15 s. "
     "With the second start at every fit whose reweighted fit is not good, way (a) below, the twenty-pole climb of E "
     "took 5.3 s, and Figure 356 shows where it went. At every order below twenty the reweighted fit cannot be good, so "
     "the second start from the largest peak ran, and from that start,"),
    ("the refinement uses all its 100 evaluations: 19 of E's 22 fits run such a start, 18 of them to the limit, and "
     "the second starts take 4.9 s of the 7.5 s the refinements take in Python.",
     "the refinement used all its 100 evaluations: 19 of E's 22 fits ran such a start, 18 of them to the limit, and "
     "the second starts took 4.9 s of the 7.5 s the refinements took in Python."),
    ("would make the same climb about 2.3 times as long, some 12 s. Three ways were open, and the build keeps the "
     "first, as Section 111.14 decided:",
     "would have made the same climb about 2.3 times as long, some 12 s. Three ways were open, and the build first "
     "kept the first, as Section 111.14 decided:"),
]
KEPT_ANCHOR = "The user kept (a), since the order stays in the user's hands."
KEPT_NEW = (
    "The user first kept (a), since the order stays in the user's hands: Fixed Order fits exactly the numbers of poles "
    "and zeros typed, so one pole fewer than Max Order found is one number changed and Fit, and a pole can be deleted "
    "by hand in a free table, with Eq. 464's correction of the gain when it lies more than ten times above the band. "
    "Then the user chose (b), since a fit of twenty poles is hard without a good start, whatever its second start: the "
    "second start now runs where it can change the outcome, for the closest fit that ends a climb without a good fit "
    "and for Fixed Order, and when it makes that fit good, the zeros are reduced and the pairs cancelled as for any "
    "good fit. A start the user gives, a table edited by hand, is fitted again with Refine (below). The climb of E now "
    "takes 3.2 s in the gateway rather than 5.3 s (release, Windows; Table 285) and 3.7 s on the Linux test computer "
    "rather than 6.2 s; in Python 5.3 s, and run back to back on the same PC 5.6 to 6.3 s against 11.1 to 11.3 s with "
    "(a). Its fits and outcome are those of (a), as are every other setting's in Table 285: E's, B's and C's climbs end "
    "good and so run no second start, and the rows of Fixed Order run it as before.")
CENSUS_OLD = ("*Figure 356. Response E's climb with Max Order (ten modes, 800 points, Section 111.3): for each fit, the "
              "evaluations of the refinement from the reweighted fit and, where that fit is not good, from the largest "
              "peak;")
CENSUS_NEW = ("*Figure 356. Response E's climb with Max Order (ten modes, 800 points, Section 111.3) with the second "
              "start of way (a), at every fit whose reweighted fit is not good: for each fit, the evaluations of the "
              "refinement from the reweighted fit and, where that fit is not good, from the largest peak; with way (b) "
              "no second start runs, since the climb ends good;")
DIALOG_OLD = "and the gain and the delay typed."
DIALOG_NEW = (
    "and the gain and the delay typed. Refine fits the table shown again: its roots not marked fixed are the start "
    "and the marked ones stay fixed, the refinement of Eq. 454 runs alone at the table's orders, from the table's "
    "delay when the setup fits one, and the result, which the status line calls Refined, replaces the table, or the "
    "measurement's fit when that is shown (`interfaces.md`, Section 13.8). So a pole knocked off a fit by hand, or "
    "one added, is fitted again with the others. A free table keeps its roots' fixed marks: a copy takes them along, "
    "and a deleted root takes its mark with it.")
RENDER_OLD = ("and the dialog of Figure 357. Every Node page check passes,")
RENDER_NEW = (
    "and the dialog of Figure 357. Refine was rendered the same way: A's fit at Fixed Order 6/6 with Cancel pairs, 3 "
    "poles and 3 zeros left, copied to table 1, its pair of zeros deleted and Refine clicked; the page sent a start of "
    "a pair and a real pole, one zero and the delay of 0.25 ms, and the reply, refined at 3 poles and 1 zero with "
    "$\\chi^2_\\nu = 0.8293921574195227$, replaced table 1. Every Node page check passes,")
LEFT_ANCHOR = "**What is left.** The loopback through the generator's filter and a real device"
LEFT_NEW = (
    "**What is left.** The loop through a real device is measured and fitted in Section 111.16, the E2x2's analog loop; "
    "the loop through the generator's filter, whose roots are known, is not measured yet. The warning's number, 8, and "
    "the floor's default (Section 111.16) wait for the user's word.")

S16_HEAD = ("### 111.16 The E2x2's analog loop fitted live: its corners at 4.50 Hz and 89.3 kHz are four high-pass poles "
            "and the converters' filter edge")
S16_PARAS = [
    "Section 111.14's order of the build ends with a loop through a real device. The user asked for the E2x2's analog "
    "loop, recalling two poles near 5 Hz and 90 kHz, and freed the interface for it. The loop was measured through the "
    "engine and the gateway as the FRA page measures and fitted by the gateway's code. This section gives the runs, "
    "the fits of Table 286 and Figure 358, and what they say about the loop and about the floor of Eq. 459.",

    "**The runs.** `scripts_archive/pz_fit/pzfit_loopback_live.py` starts the engine in exclusive mode at 192 kHz on "
    "the E2x2's endpoints Analog 1/2 and Playback 1/2, with line output 1 cabled to line input 1, and the gateway on a "
    "port and a home folder of its own, and sends the FRA page's messages over the WebSocket. A pilot run of five "
    "points at $-30$ dBFS read the loop's gain, $-33.67$ dB at mid band, so the runs played at $-10$ dBFS and the input "
    "stayed below $-43$ dBFS. The first session's stepped run took 81 points from 2 Hz to 95 kHz in 83 s, with an SNR "
    "of 63 dB at 2 Hz, 99 to 108 dB from 100 Hz to 20 kHz and 68 dB at 95 kHz, and its fits were asked for as the "
    "dialog asks (`research_records/pz_fit/loopback_live_first_session.txt`). Its two highest points lie on a steep "
    "edge and its lowest on the high-pass's slope, so a second session added 12 points from 0.5 to 20 Hz, with the "
    "engine's ring at 40 s for the 32 s that the lowest point dwells, and 25 points from 60 to 95.9 kHz "
    "(`loopback_live_second_session.txt`). Output 1 to input 1 answered at once; the script would have tried the "
    "second pair had the pilot found no signal.",

    "**The second session's phase carried one USB packet.** A stepped run takes the delay kept from the session's "
    "first alignment (Section 89). In the second session the loop's delay changed by one USB packet after the pilot "
    "run had aligned, 24 frames at 192 kHz, a step that the kept delay does not follow (Section 89.5): against the "
    "first session, the top band's phase carries an advance of 23.9956 frames, and the two sessions' kept delays, "
    "9931.3588 and 9907.3625 frames, differ by 23.9963. Shifted by that difference, the second session agrees with the "
    "first within 0.0016 dB and 0.19° from 63 to 83 kHz, and within 0.015 dB and 0.23° from 2.7 to 20 Hz, where the "
    "first session's points are interpolated between their neighbours (`scripts_archive/pz_fit/pzfit_loopback_merge.py`, "
    "`research_records/pz_fit/loopback_merged_fits.txt`). The merged measurement takes the second session's points "
    "below 2 Hz and from 60 kHz and the first's between them: 107 points from 0.5 Hz to 95.9 kHz, each with its SNR.",

    "**The corners lie where the user recalled them, but neither is one pole.** The gain is 3 dB below its mid-band "
    "value at 4.50 Hz and at 89.3 kHz, interpolated in $\\log f$ between points (Figure 358a). Below 1 Hz it falls by "
    "16 dB per octave and its phase reaches 240.3° at 0.5 Hz, where one pole gives at most 6 dB per octave and 90°. "
    "Above 88.7 kHz it falls by 12.7 dB to $-15.5$ dB at 95.9 kHz, 222 dB per octave over the last step, while the "
    "phase turns from $-100^\\circ$ to $-287^\\circ$: the edge of the converters' digital filters below the Nyquist frequency of "
    "96 kHz, which no pole of an analog circuit gives.",

    "**At a floor of 0 the fit follows departures of thousandths of a dB.** With the dialog's defaults, Max Order with "
    "the bounds 20 and 20, SNR weights and a floor of 0, the first session's 81 points ended at the bounds: the "
    "closest fit, 20 poles and 20 zeros with $\\chi^2_\\nu = 67.9$, made in the gateway in 1.1 s (Table 286). No "
    "rational function of that order follows the filters' edge within the noise of its points. Without the edge, up "
    "to 50 kHz, the fit is good, but at 18 or 19 poles and as many zeros, most of them pairs of a pole and a zero "
    "within 0.3 % of each other: at 21, 101 and 408 Hz and at 7.3, 14.3, 24.4 and 33.6 kHz in the first session's "
    "fit. At an SNR of 100 dB the test of Eq. 456 asks the fit to stay within about $10^{-5}$ of each point, 0.0001 "
    "dB, and these pairs follow departures from a fit of few roots of up to 0.014 dB and 0.1°, which a measurement at "
    "that SNR resolves (Figure 358c). None of the pairs is cancelled: without any one of them the fit no longer "
    "passes the test.",

    "**A floor of $10^{-3}$ gives the loop's own roots.** The floor of Eq. 459 bounds each point's relative noise from "
    "below. At $10^{-3}$, 0.0087 dB and 0.057°, Max Order ends good at 6 poles and 5 zeros up to 50 kHz in 0.05 s, "
    "within 0.014 dB and 0.10° of every point, and at 13 poles and 12 zeros over all 107 points. Each Max Order fit at "
    "a floor of $10^{-3}$ or $10^{-2}$ has the same three lowest poles within 0.2 %, 0.83, 1.56 and 3.81 Hz, and three "
    "zeros within 0.2 Hz of the origin, at $+0.187$ Hz and $0.023 \\pm j0.191$ Hz, below the lowest point.",

    "**The zeros near the origin stand for a fourth pole below the band.** Three zeros at $+a$ and $\\pm ja$ make "
    "$(s - a)(s^2 + a^2) = s^3 - a s^2 + a^2 s - a^3$, which is $s^4/(s + a)$ without its remainder $a^4/(s + a)$; at "
    "0.5 Hz with $a = 0.19$ Hz the remainder is $(0.19/0.5)^4 = 2$ % of $s^3$. Three zeros so placed are thus the "
    "fit's stand-in for four zeros at the origin and a fourth pole near $-a$. With four zeros fixed at the origin, "
    "Fixed Order with four poles passes the test from 0.5 Hz to 1 kHz ($\\chi^2_\\nu = 1.13$ at the floor $10^{-3}$), "
    "and Max Order up to 50 kHz and over all points ends good with the same four poles within 0.3 % (Table 286). The "
    "fit over all points, drawn in Figure 358, gives the high-pass",
]
EQ467 = ("$$\nH_\\mathrm{HP}(f) = \\prod_{i=1}^{4} \\frac{jf}{jf + p_i}, \\qquad p_i = 0.269,\\ 0.762,\\ 1.608,\\ "
         "3.795\\ \\mathrm{Hz}, \\tag{467}\n$$")
S16_MID = ("with $p_i$ the poles of Table 286's last row in hertz. At the measured corner, $f = 4.499$ Hz, its gain is")
EQ468 = ("$$\n\\lvert H_\\mathrm{HP}(f) \\rvert^2 = \\prod_{i=1}^{4} \\frac{f^2}{f^2 + p_i^2} = 0.99644 \\times "
         "0.97214 \\times 0.88671 \\times 0.58425 = 0.50183, \\tag{468}\n$$")
S16_PARAS2 = [
    "which is $-2.994$ dB. At 0.5 Hz Eq. 467 gives $-34.54$ dB and a phase of $\\sum_i \\arctan(p_i/f) = 240.2^\\circ$, "
    "against the measured $-34.56$ dB and 240.31°. The pole near 5 Hz is thus the corner of four poles, of which the "
    "highest, 3.795 Hz, gives $-2.33$ dB of the $-2.99$ dB at the corner. Which part of the loop each pole belongs to, "
    "the fit cannot say.",

    "**The edge takes pairs of high $Q$ near the Nyquist frequency.** Over all points the fit also needs 7 poles and "
    "11 zeros above 38 kHz (Table 286's last row): pole pairs of $Q$ 13.6 and 9.5 at 91.3 and 95.1 kHz, a zero pair "
    "of $Q$ 46 at 96.0 kHz, the Nyquist frequency, and a real pole and a pole pair in the right half-plane at 56 and "
    "68 kHz. Such pairs crowd a sharp filter's edge, as an elliptic filter's do; they describe the converters' "
    "filters as measured, not an analog pole near 90 kHz. Below the edge the gain falls by 0.58 dB at 48.5 kHz while "
    "the phase leads by up to 18° at 42 kHz, after the alignment; a pole in the left half-plane would lag. The fits "
    "take that with roots in the right half-plane, which with zeros mirrored about the imaginary axis act as all-pass "
    "sections, and the fitted delay trades with them: it lies between $-0.77$ and $+2.85$ frames across Table 286 and "
    "is not the loop's latency, which is the kept delay, 9907.36 frames or 51.60 ms.",

    "**What follows for the settings.** The floor's default of 0 suits the synthetic responses of Section 111.3, whose "
    "noise is their only departure from the model, and measurements of modest SNR. A stepped sine at 100 dB resolves "
    "departures of 0.01 dB, and Max Order then climbs to near-cancelling pairs or to the bounds. Three cases, for the "
    "user to choose:",
]
S16_CASES = [
    "(1) the default stays 0, and the user raises the floor when a fit ends at the bounds or keeps near-cancelling "
    "pairs;",
    "(2) a default of $10^{-3}$, which here gives the loop's high-pass poles in one Fit, and which a measurement whose "
    "noise lies above it, such as Section 111.3's at an SNR of 20 dB, does not feel;",
    "(3) the default stays 0, and the status line names the floor when Max Order ends at the bounds or keeps pairs "
    "whose pole and zero lie within 1 % of each other.",
]
FIG358 = ("![Figure 358](figures/framework_pzfit_loopback.png)\n\n"
          + wrap("*Figure 358. The E2x2's analog loop, line output 1 to line input 1 at 192 kHz, as measured in two "
                 "sessions (the second shifted by 23.9963 frames, one USB packet), and the fit over all 107 points "
                 "(Max Order, floor $10^{-3}$, four zeros fixed at 0 Hz; 11 poles and 11 zeros free, "
                 "$\\chi^2_\\nu = 1.01$): (a) the gain against its mid-band value of $-33.67$ dB, with the points 3 dB "
                 "down at 4.50 Hz and 89.3 kHz and the four high-pass poles of Eq. 467 as ticks; (b) the phase; (c) "
                 "the relative deviation $\\lvert H_\\mathrm{fit} / H - 1 \\rvert$ of this fit and of the fit at a "
                 "floor of 0 up to 50 kHz (19 poles and 19 zeros), against each point's noise $10^{-\\mathrm{SNR}/20}$ "
                 "and the floor. Roots: `research_records/pz_fit/loopback_merged_fits.txt`; drawing: "
                 "`scripts_archive/pz_fit/fig_pzfit_loopback.py`.*"))
T286_CAPTION = wrap(
    "*Table 286. Fits of the E2x2's analog loop (line output 1 to line input 1, 192 kHz): the data and region, the "
    "setting (SNR weights and the delay fitted unless the row says otherwise), the outcome, the fits made, the free "
    "poles and zeros, $\\chi^2_\\nu$, the fit's largest deviation from the points of its region in gain and phase, "
    "and the poles below 5 Hz in hertz (a pair by its modulus and $Q$). The first two rows were fitted in the gateway "
    "during the run, the others by `pzfit_check --reply`, the gateway's own code; every root is in "
    "`research_records/pz_fit/loopback_refit_first_session.txt` and `loopback_merged_fits.txt`.*")

README_ROWS = [
    ("`pz_fit/pzfit_loopback_live.py`",
     "The curve fit on a cabled analog loop, live: starts the engine in exclusive mode on the named endpoints "
     "(default the E2x2's Analog 1/2 and Playback 1/2 at 192 kHz) and the gateway on a port and a home folder of its "
     "own, measures the loop with the FRA page's stepped-sine messages over the WebSocket (a pilot of five points at "
     "-30 dBFS sets the level; no signal: exit code 3, for another pair), and sends the fit requests as the dialog "
     "does; `--band` for runs of their own, `--no-fit`, `--ring-seconds`. Writes the results, requests and replies "
     "to the ignored `research_records/pz_fit/local/`. Arguments: the engine and gateway programs.",
     "`research_records/pz_fit/loopback_live_first_session.txt` and `loopback_live_second_session.txt` (plan Section "
     "111.16)"),
    ("`pz_fit/pzfit_loopback_refit.py`",
     "The first session's measurement fitted again by `pzfit_check --reply` with the settings changed: regions, "
     "delay, fixed zeros at the origin, Fixed Order at low orders; each fit's roots and its deviation from the "
     "points inside and above its region. Argument: the `pzfit_check` program.",
     "`research_records/pz_fit/loopback_refit_first_session.txt` (plan Table 286)"),
    ("`pz_fit/pzfit_loopback_merge.py`",
     "The two sessions put together: the second session's delay step of one USB packet estimated where the runs "
     "overlap, the second session shifted by the two sessions' kept delays' difference and checked against the "
     "first, the merged measurement of 107 points, and its fits by `pzfit_check --reply` (Max Order at floors 0, "
     "$10^{-3}$ and $10^{-2}$, Fixed Order for the high-pass, four zeros fixed at the origin). Argument: the "
     "`pzfit_check` program.",
     "`research_records/pz_fit/loopback_merged_fits.txt` (plan Section 111.16, Table 286)"),
    ("`pz_fit/fig_pzfit_loopback.py`",
     "Plan Figure 358: the loop's gain and phase with the fit over all points, and the deviations of two fits "
     "against each point's noise and the floor; the PDF to the ignored `research_records/pz_fit/local/`.",
     "Plan"),
    ("`pz_fit/notes_pzfit_loopback.py`",
     "Section 111.15 brought to way (b) and Refine (Table 285 rebuilt from the release record with three Refine "
     "rows), Section 111.16 with Table 286 from the saved replies, Eqs. 467 and 468 and Figure 358, these rows; keeps "
     "section111.md equal to the plan's Section 111.",
     "Historical"),
    ("`pz_fit/commit_pzfit_loopback.py`",
     "The commit of way (b), Refine and Section 111.16 through a temporary index, the shared files as the committed "
     "versions with these changes alone.",
     "Historical"),
]
README_EDITS = [
    ("(about 14 s): writes", "(about 8 s): writes"),
    ("and the whole fit for 14 settings with what it must return;",
     "and the whole fit for 14 settings and 3 Refines with what it must return, the second start as way (b) of "
     "Section 111.15 has it (`SECOND_START = \"every\"` gives way (a));"),
    ("SciPy's status and time: the second starts from the peak at the orders below twenty use up their 100 "
     "evaluations;",
     "SciPy's status and time, with the second start of way (a) at every fit: the second starts from the peak at "
     "the orders below twenty use up their 100 evaluations;"),
    ("with `--check-exe` a fit asked for by the page and answered by the gateway's own code (`pzfit_check --reply`), "
     "the reply shown.",
     "with `--check-exe` a fit asked for by the page and answered by the gateway's own code (`pzfit_check --reply`), "
     "the reply shown, then a fit of Fixed Order 6/6 with Cancel pairs copied to table 1, a pair of zeros deleted "
     "and Refine clicked, its reply replacing table 1."),
]


def main():
    text = PLAN.read_bytes().decode("utf-8")
    assert "\r\n" not in text
    for pat, top in ((r"\\tag\{(\d+)\}", 466), (r"\*Table (\d+)\.", 285), (r"\*Figure (\d+)\.", 357)):
        hi = max(int(x) for x in re.findall(pat, text))
        assert hi == top, (pat, hi)
    t285, _ = table285()
    t286 = table286()
    blocks = text.split("\n\n")
    edit_block(blocks, "`gateway/src/pz_fit.cpp` holds it.", [(GATEWAY_OLD, GATEWAY_NEW)])
    edit_block(blocks, "With it the climb of response E takes 5.3 s", [(JAC_OLD, JAC_NEW)])
    edit_block(blocks, "**The gateway agrees with the Python reference to rounding.**", AGREE_EDITS)
    edit_block(blocks, CAPTION_OLD, [(CAPTION_OLD, CAPTION_NEW)])
    hits = [i for i, b in enumerate(blocks) if b.startswith("| Response and setting | Outcome | Fits |")]
    assert len(hits) == 1
    blocks[hits[0]] = t285
    edit_block(blocks, "**Where the time goes.**", TIME_EDITS)
    hits = [i for i, b in enumerate(blocks) if KEPT_ANCHOR in " ".join(b.split("\n"))]
    assert len(hits) == 1
    blocks[hits[0]] = wrap(KEPT_NEW)
    edit_block(blocks, CENSUS_OLD, [(CENSUS_OLD, CENSUS_NEW)])
    edit_block(blocks, "**The FRA page's dialog.**", [(DIALOG_OLD, DIALOG_NEW)])
    edit_block(blocks, "**Checked without a gateway.**", [(RENDER_OLD, RENDER_NEW)])
    hits = [i for i, b in enumerate(blocks) if LEFT_ANCHOR in " ".join(b.split("\n"))]
    assert len(hits) == 1 and hits[0] == len(blocks) - 1, hits
    blocks[hits[0]] = wrap(LEFT_NEW)
    text = "\n\n".join(blocks).rstrip("\n")
    s16 = [S16_HEAD] + [wrap(p) for p in S16_PARAS] + [EQ467, wrap(S16_MID), EQ468] + [wrap(p) for p in S16_PARAS2]
    s16 += ["\n".join(wrap(c, "- ", "  ") for c in S16_CASES), T286_CAPTION, t286, FIG358]
    text += "\n\n" + "\n\n".join(s16) + "\n"
    long = [ln for ln in text[text.index("## 111. A curve fit"):].split("\n")
            if len(ln) > WIDTH and not ln.startswith("|") and not ln.startswith("#")]
    print(f"lines of Section 111 over {WIDTH} characters outside tables and headings: {len(long)}")
    for ln in long[:5]:
        print("   ", ln[:90], len(ln))
    PLAN.write_bytes(text.encode("utf-8"))
    sec = text[text.index("## 111. A curve fit"):]
    SECTION.write_bytes(sec.replace("\n", "\r\n").encode("utf-8"))
    # the archive README: three rows updated, the new rows after the last pz_fit row
    rd = README.read_bytes().decode("utf-8")
    crlf = "\r\n" in rd
    rd = rd.replace("\r\n", "\n")
    for old, new in README_EDITS:
        assert rd.count(old) == 1, old[:60]
        rd = rd.replace(old, new)
    last = "| `pz_fit/commit_pzfit_kept.py` |"
    lines = rd.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith(last)]
    assert len(at) == 1
    new = [f"| {a} | {b} | {c} |" for a, b, c in README_ROWS]
    lines[at[0] + 1:at[0] + 1] = new
    rd = "\n".join(lines)
    README.write_bytes((rd.replace("\n", "\r\n") if crlf else rd).encode("utf-8"))
    print(f"plan written; section111.md equal; README: {len(README_EDITS)} rows changed, {len(new)} added")


if __name__ == "__main__":
    main()

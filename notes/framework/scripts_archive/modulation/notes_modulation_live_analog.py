"""Plan Section 105 brought up to the run of the modulation's live check with the analog loop cabled (the E2x2's output 1
to input 1; frontend/checks/genmod_live_check.py on the Linux test computer at 48 kHz). In framework_plan.md:

- the measured error of the integrator's delay (the sentence after Eq. 430) from the new run;
- the paragraph on the run (digital and analog loops, the number of checks) and a new paragraph on the analog loop: its
  gain, its noise in one line from the lines the theory puts at zero, the excess that comes with the carrier, and the
  first run with the cable out; Table 247 with a column for the analog loop; the gateway's paragraph without the
  sentences on the missing cable; Figure 307's caption with the analog lines.

The numbers are read from research_records/modulation/live_e2x2/local/: the run's log (genmod_live_check_48k.log), its
saved lines (genmod_live_48k.json) and the first run's log (genmod_live_check_48k_cable_out.log). Also the archive's
rows of live_records.py, live_check_numbers.py, fig_mod_live_lines.py and genmod_live_run.sh, and this script's row.

Each shared file must equal HEAD's blob before it is edited. With --commit the edits are made again on HEAD's blobs,
each working file must equal the result, and the shared files with the changed scripts and Figure 307's PNG are
committed through a temporary index with a guarded ref update; the shared index's entries for these paths are reset
and every path is compared with its committed blob. --revert undoes the working tree's edits. Nothing is pushed.

Run:  python notes_modulation_live_analog.py <repository root> [--commit | --revert]"""
import argparse
import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
AREADME = "notes/framework/scripts_archive/README.md"
SHARED = [PLAN, AREADME]
LOCAL = "notes/framework/research_records/modulation/live_e2x2/local"
LOG = LOCAL + "/genmod_live_check_48k.log"
LOG0 = LOCAL + "/genmod_live_check_48k_cable_out.log"
LINES = LOCAL + "/genmod_live_48k.json"
ARCH = "notes/framework/scripts_archive/modulation/"
NEW_FILES = ["notes/framework/figures/framework_mod_live_lines.png", ARCH + "live_records.py",
             ARCH + "live_check_numbers.py", ARCH + "fig_mod_live_lines.py", ARCH + "genmod_live_run.sh",
             ARCH + "notes_modulation_live_analog.py"]
WIDTH = 120
A = 0.1  # FS, the carrier at -20 dBFS
MESSAGE = ("The modulation's live check with the analog loop cabled: all 88 checks passed on the Linux test computer "
           "through the E2x2 at 48 kHz, the analog loop's gain -24.72 dB and every line over the carrier's within "
           "1.9e-5 of the carrier, its zero lines at the loop's noise; plan Section 105 (the run, a paragraph on the "
           "analog loop, Table 247's analog column, Figure 307 with the analog lines), the archive's scripts and rows "
           "(scripts_archive/modulation/notes_modulation_live_analog.py)\n")


# ---- the run's numbers ----------------------------------------------------------------------------------------------

def parse(text):
    out = {}
    for m in re.finditer(r"(?m)^  ok   (.+?): value ([-+0-9.eE]+|nan), reference ([-+0-9.eE]+|nan), "
                         r"error ([-+0-9.eE]+|nan), tolerance ([-+0-9.eE]+)$", text):
        out[m.group(1)] = (float(m.group(2)), float(m.group(4)))
    return out


def pick(d, prefix, part):
    keys = [k for k in d if k.startswith(prefix + ": ") and part in k]
    if len(keys) != 1:
        raise SystemExit(f"log: {prefix!r} with {part!r} matched {keys}")
    return d[keys[0]]


def sci(v):
    if v == 0:
        return "0"
    e = int(math.floor(math.log10(abs(v))))
    a = v / 10 ** e
    if round(a, 1) >= 10:
        a, e = a / 10, e + 1
    return f"${a:.1f} \\times 10^{{{e}}}$"


def analog_line(text):
    m = re.search(r"output 1 sends (-?[\d.]+) dBFS \(the output ring\), input 1 hears (-?[\d.]+) dBFS: gain "
                  r"(-?[\d.]+) dB", text)
    if not m:
        raise SystemExit("log: the analog loop's line not found")
    return m.group(1), m.group(2), m.group(3)


def numbers(root):
    text = (root / LOG).read_text(encoding="utf-8")
    d = parse(text)
    nok, nfail = len(re.findall(r"(?m)^  ok ", text)), len(re.findall(r"(?m)^  FAIL ", text))
    if nfail or "all checks passed" not in text:
        raise SystemExit("the log holds a failed check")
    sent, heard, gdb = analog_line(text)
    sent0, heard0, _ = analog_line((root / LOG0).read_text(encoding="utf-8"))
    cases = [("carrier", "carrier"), ("AM", "AM"), ("AM-SC", "AM-SC"), ("PM", "PM"), ("FM", "FM"),
             ("AM by a square", "AM by a square"), ("AM by a row", "AM by a row"), ("FM by a row", None),
             ("AM by an input", None), ("index 15", "index 15, played though warned of"), ("off", "off")]
    rows = {}
    for name, closed in cases:
        r = {"loop": pick(d, name, "input 3 against output 3")[0]}
        r["closed"] = pick(d, closed, "closed form")[0] if closed else pick(d, name, "output lines")[0]
        if name != "index 15":
            r["lines"] = pick(d, name, "input 3's lines")[0]
        if name not in ("carrier", "AM by a square", "index 15"):
            r["analog"] = pick(d, name, "(the analog loop)")[0]
        rows[name] = r
    data = json.loads((root / LINES).read_text(encoding="utf-8"))
    rec = [r for r in data["cases"] if r["kind"] == "analog"]
    gain = rec[0]["gain"]
    zero = [p["measured_rel"] for r in rec for p in r["lines"] if p["expected_rel"] == 0.0]
    nlines = sum(len(r["lines"]) for r in rec)
    zrms = math.sqrt(sum(z * z for z in zero) / len(zero))
    ag = A * gain
    noise_line = zrms * ag  # FS rms: the noise read as a line in one bin of 1 Hz
    rel = {r["case"]: [abs(p["measured_rel"] / p["expected_rel"] - 1) for p in r["lines"] if p["expected_rel"] >= 0.1]
           for r in rec}
    am_sidebands = [abs(p["measured_rel"] / p["expected_rel"] - 1) for r in rec if r["case"] in
                    ("AM", "AM by a row", "AM by an input") for p in r["lines"] if 0.1 <= p["expected_rel"] < 0.5]
    fm_an = max(abs(p["measured_rel"] - p["expected_rel"]) for r in rec if r["case"] == "FM" for p in r["lines"])
    delay, delay_err = pick(d, "FM by a row", "delay")
    return {"rows": rows, "nok": nok, "sent": sent, "heard": heard, "gdb": gdb, "sent0": sent0, "heard0": heard0,
            "gain": gain, "nzero": len(zero), "nlines": nlines, "zrms": zrms, "ag": ag, "noise_line": noise_line,
            "density": 20 * math.log10(noise_line), "am_ppm": max(am_sidebands) * 1e6,
            "amsc_ppm": max(rel["AM-SC"]) * 1e6, "delay_err": delay_err,
            "an_max": max(r["analog"] for r in rows.values() if "analog" in r), "fig_an": fm_an,
            "out_max": max(r["closed"] for k, r in rows.items() if k not in ("FM by a row", "AM by an input")),
            "loop_max": max(r["loop"] for r in rows.values()),
            "line_max": max(r["lines"] for r in rows.values() if "lines" in r),
            "fig_max": max(rows["FM"]["lines"], rows["FM by a row"]["lines"])}


# ---- text -----------------------------------------------------------------------------------------------------------

def atoms(par):
    out, cur, math_on, code_on = [], "", False, False
    for ch in par:
        if ch == "$" and not code_on:
            math_on = not math_on
        elif ch == "`" and not math_on:
            code_on = not code_on
        if ch == " " and not math_on and not code_on:
            if cur:
                out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        out.append(cur)
    if math_on or code_on:
        raise SystemExit(f"an open math or code span in: {par[:80]}")
    return out


def wrap(par, width=WIDTH):
    for w in range(width, width - 30, -1):
        lines, line = [], ""
        for a in atoms(par):
            if line and len(line) + 1 + len(a) > w:
                lines.append(line)
                line = a
            else:
                line = a if not line else line + " " + a
        lines.append(line)
        if not any(re.match(r"(\d+[.)]|[-+*>#|])(\s|$)", x) for x in lines[1:]) and max(map(len, lines)) <= width:
            return "\n".join(lines)
    raise SystemExit(f"no wrapping for: {par[:80]}")


def fill(s, n):
    values = {"@NOK@": str(n["nok"]), "@OUTMAX@": sci(n["out_max"]), "@LOOPMAX@": sci(n["loop_max"]),
              "@LINEMAX@": sci(n["line_max"]), "@FIGMAX@": sci(n["fig_max"]), "@FIGAN@": sci(n["fig_an"]),
              "@ANMAX@": sci(n["an_max"]), "@SENT@": f"${n['sent']}$", "@HEARD@": f"${n['heard']}$",
              "@HEARD0@": f"${n['heard0']}$", "@GDB@": f"${n['gdb']}$",
              "@NLINES@": str(n["nlines"]), "@NZERO@": str(n["nzero"]), "@ZRMS@": sci(n["zrms"]),
              "@AG@": sci(n["ag"]), "@NOISE@": sci(n["noise_line"]), "@NOISERAW@": sci(n["noise_line"]).strip("$"),
              "@DENS@": f"${n['density']:.0f}$", "@DIFF@": f"{-146 - round(n['density']):.0f}",
              "@AMPPM@": f"{n['am_ppm']:.0f}", "@AMSCPPM@": f"{math.ceil(n['amsc_ppm']):.0f}"}
    for key, value in values.items():
        s = s.replace(key, value)
    if "@" in re.sub(r"`[^`]*`", "", s):
        raise SystemExit(f"a placeholder left in: {s[:80]}")
    return s


OLD_RUN_HEAD = "**Every check passed through the E2x2's digital loops.**"
NEXT_HEAD = "**The check runs again with one command.**"

P_RUN = (r"**Every check passed through the E2x2's digital and analog loops.** On the Linux test computer the check ran "
         r"through the E2x2 at 48 kHz in exclusive mode, from a release build of main in a scratch home folder "
         r"(`scripts_archive/modulation/genmod_live_run.sh`), and all @NOK@ checks passed (Table 247; "
         r"`research_records/modulation/live_e2x2/local/genmod_live_check_48k.log`). The output ring matched the "
         r"closed forms within @OUTMAX@ FS, the rounding of float32. The digital loop returned every sample within "
         r"@LOOPMAX@ FS of what the engine sent, less than half a step of 24 bits "
         r"($2^{-24} = 5.96 \times 10^{-8}$ FS), so it returns each sample rounded to 24 bits and otherwise "
         r"unchanged. Every line on the digital loop's input lay within @LINEMAX@ FS of the theory, down to FM's "
         r"$J_7(2)$ at $-75.1$ dBc (Figure 307), and FM by another row was 15 frames late, as Eq. (425) gives.")

P_ANALOG_TEXT =(r"**Through the analog loop the lines agree to within the loop's own noise and distortion.** Output 1 "
                 r"was cabled to input 1, so the lines also passed the interface's converters and its front-panel "
                 r"gain, which no program can read: the interface's USB mixer gives only its digital volumes, all at "
                 r"their top, 0 dB. In the first case the carrier came back at @HEARD@ dBFS for @SENT@ dBFS sent, a "
                 r"loop gain $G$ of @GDB@ dB, which the check divides out of every later line. In the eight cases at "
                 r"$f_c = 10u$ the @NLINES@ lines compared, each over the carrier's level after the loop, matched the "
                 r"theory within @ANMAX@ of the carrier. The @NZERO@ lines that the theory puts at zero held @ZRMS@ of "
                 r"the carrier rms, the loop's noise in one line: with the carrier at $A\,G$ = @AG@ FS on the input, "
                 r"that noise is a line of @NOISE@ FS rms, the noise of a density of "
                 r"$20\log_{10}(@NOISERAW@)$ = @DENS@ dBFS/$\sqrt{\mathrm{Hz}}$ in a bin of 1 Hz (0 dB being a "
                 r"full-scale sine's power in 1 Hz), @DIFF@ dB below the $-146$ dBFS/$\sqrt{\mathrm{Hz}}$ measured on "
                 r"this loop at another gain setting (`loopback_48k.log`). The lines that carry a signal differ by "
                 r"more than that noise: the sidebands of AM read up to @AMPPM@ parts per million of their size low, "
                 r"while the sidebands of the suppressed carrier, at the same frequencies, were within @AMSCPPM@ parts "
                 r"per million. The excess comes with the carrier, so the loop's response, the same at the same "
                 r"frequencies, cannot cause it, while products of the carrier and the sidebands through the loop's "
                 r"own distortion fall on the sidebands (`live_check_numbers.py`). A first run, with the cable out, "
                 r"found input 1 silent (@HEARD0@ dBFS for @SENT@ dBFS sent) and left the analog comparisons out with "
                 r"that message, as designed (`genmod_live_check_48k_cable_out.log`).")

TABLE_CAPTION = (r"*Table 247. The cases of the modulation's live check through the E2x2 at 48 kHz, with the lines of "
                 r"each in units of the carrier's level $A$ (carrier $f_c$ = 1 kHz at $-20$ dBFS, $f_m$ = 100 Hz "
                 r"unless given) and the largest differences measured: in FS, the output ring against the closed form "
                 r"(for cases 8 and 9, its lines against the theory), the digital loop's input 3 against output 3, and "
                 r"input 3's lines against the theory; as a fraction of the carrier, the analog loop's input 1, each "
                 r"line over the carrier's, against the theory. From "
                 r"`research_records/modulation/live_e2x2/local/genmod_live_check_48k.log`.*")

ROWS = [
    ("carrier", "1. The carrier alone", r"1 at $f_c$"),
    ("AM", r"2. AM by the own sine, $m = 0.5$, its phase 30° at output frame 0",
     r"1 at $f_c$; $m/2 = 0.25$ at $f_c \pm f_m$"),
    ("AM-SC", r"3. AM with the carrier suppressed, $m = 0.8$", r"0 at $f_c$; $m/2 = 0.4$ at $f_c \pm f_m$"),
    ("PM", r"4. PM by the own sine, $\beta = 1$ rad, its phase 45°",
     r"$\lvert J_k(1)\rvert$ at $f_c + k f_m$, $\lvert k\rvert \le 5$"),
    ("FM", r"5. FM by the own sine, $\Delta f$ = 200 Hz", r"$\lvert J_k(2)\rvert$, $\lvert k\rvert \le 7$"),
    ("AM by a square", r"6. AM by the own square of 1 kHz, $m = 0.5$, on a carrier of 12 kHz",
     r"1 at $f_c$; $2m/(\pi k)$ at $f_c \pm k f_m$ for odd $k \le 9$, 0 for even $k$ and $k = 11$"),
    ("AM by a row", r"7. AM by another row, tone 2 at $a = 0.5$ FS, $m = 0.6$ per FS",
     r"1 at $f_c$; $m a/2 = 0.15$ at $f_c \pm f_m$"),
    ("FM by a row", r"8. FM by another row, 400 Hz per FS ($\Delta f$ = 200 Hz)",
     r"$\lvert J_k(2)\rvert$, $\lvert k\rvert \le 7$"),
    ("AM by an input", r"9. AM by input 4 (tone 2 returned), raw ring, $m = 1$ per FS",
     r"1 at $f_c$; $m a/2 = 0.25$ at $f_c \pm f_m$"),
    ("index 15", r"10. FM by the own sine with an index of 15 at 1 kHz, warned of and played",
     r"Lines beyond $0.45\,f_s$ fold; not compared"),
    (None, r"11. Tone 2 modulated by tone 1 while tone 1 takes tone 2", r"Refused"),
    ("off", r"12. The modulation switched off", r"1 at $f_c$"),
]

P_GATEWAY = (r"The gateway's highest lines followed the Bessel orders, as in Table 229: 1100 Hz for AM by a sine, 1700 "
             r"Hz for PM with $\beta = 1$ (order 7: $\lvert J_7(1)\rvert = 1.5 \times 10^{-6}$, while "
             r"$\lvert J_8(1)\rvert = 9.4 \times 10^{-8}$ lies below the floor of $10^{-7}$), 2000 Hz for FM with "
             r"$\beta = 2$ (order 10), 21 000 Hz for the square's ninth harmonic, and 31 000 Hz for FM with an index "
             r"of 15 at 1 kHz (order 30, $\lvert J_{30}(15)\rvert = 1.04 \times 10^{-7}$), which gave the warning "
             r'"lines above -140 dBc reach 31000 Hz, beyond 0.45 fs (21600 Hz): they fold back"'
             r" while the setting played as set. Tone 2 modulated by tone 1 while tone 1 took tone 2 was refused, "
             r'"refused: rows modulate each other in a loop"'
             r", and tone 1's setting stayed in the engine.")

FIGURE_LINE = r"![Figure 307](figures/framework_mod_live_lines.png)"
FIGURE_CAPTION = (r"*Figure 307. The lines of a frequency modulation played through the E2x2 at 48 kHz in exclusive mode, "
                  r"each with $\Delta f$ = 200 Hz at $f_m$ = 100 Hz on a carrier of 1 kHz at $-20$ dBFS, against "
                  r"$\lvert J_k(2)\rvert$ (circles): through the digital loop (USB output 3 returned to input 3) by "
                  r"the row's own sine (dots, case 5) and by another row (crosses, case 8), each line over the "
                  r"carrier's level $A$, within @FIGMAX@ FS of the theory; and through the analog loop (output 1 "
                  r"cabled to input 1, @GDB@ dB) by the own sine (squares), each line over the carrier's level after "
                  r"the loop, within @FIGAN@ of the carrier (`scripts_archive/modulation/fig_mod_live_lines.py`, from "
                  r"the lines the check saved).*")

ARCHIVE_ROWS = {
    "live_records.py": (r"Copies the live check's log and its saved lines (`check.log` and `genmod_live.json`, as "
                        r"`genmod_live_run.sh` writes them) from the folder they were fetched into, into "
                        r"`../research_records/modulation/live_e2x2/local/` (git-ignored), the test computer's paths "
                        r"replaced by placeholders; `--suffix` names a run (the first run, with the analog cable out, is "
                        r"kept as `_cable_out`). Argument: that folder.", "Current"),
    "live_check_numbers.py": (r"The numbers plan Section 105 quotes for the live check: the highest lines at or above "
                              r"$-140$ dBc of its cases, the 24-bit step and the float32 rounding behind its "
                              r"tolerances, the phase that a delay of 15 frames gives the first lines of FM by a row "
                              r"(Eq. 430), and from the saved lines the analog loop's noise in one line and each "
                              r"line's relative error. Output in "
                              r"`../research_records/modulation/live_e2x2/local/live_check_numbers_output.txt`.",
                              "Current"),
    "fig_mod_live_lines.py": (r"Plan Figure 307: the lines of FM through the E2x2's digital loop by the own sine and "
                              r"by another row, and through its analog loop by the own sine, against "
                              r"$\lvert J_k(2)\rvert$, from the check's saved lines; the PDF in the same local folder.",
                              "Current"),
    "genmod_live_run.sh": (r"The live check as run on the Linux test computer: a release build of an exported tree (LF "
                           r"endings: `git -c core.autocrlf=false -c core.eol=lf archive`) in a scratch HOME, then "
                           r"`frontend/checks/genmod_live_check.py` on the E2x2 with the options given. Arguments: the "
                           r"work folder, then the check's options.", "Current"),
}
NEW_ROW = ("notes_modulation_live_analog.py",
           r"Plan Section 105 brought up to the run with the analog loop cabled: the run's paragraph, a paragraph on the "
           r"analog loop (its gain, its noise in one line from the lines the theory puts at zero, the excess that comes "
           r"with the carrier, the first run with the cable out), Table 247 with the analog column, Figure 307's "
           r"caption and the delay's measured error; these rows; with `--commit`, the commit of these, the changed "
           r"scripts and Figure 307 through a temporary index. Argument: the repository root.", "Historical")


def once(t, old, name):
    if t.count(old) != 1:
        raise SystemExit(f"{name}: expected one occurrence of {old[:80]!r}, found {t.count(old)}")
    return t.index(old)


def edit_plan(t, n):
    m = re.search(r"The run measured \$D = 15\$ frames to(\s+)(\$[^$]+\$) of a frame\.", t)
    if not m or len(re.findall(r"The run measured \$D = 15\$ frames to", t)) != 1:
        raise SystemExit("plan: the delay's sentence not found once")
    t = t[:m.start(2)] + sci(n["delay_err"]) + t[m.end(2):]
    start = once(t, "\n" + OLD_RUN_HEAD, "plan") + 1
    end = once(t, "\n" + NEXT_HEAD, "plan") + 1
    if end < start:
        raise SystemExit("plan: the blocks are out of order")
    old_block = t[start:end]
    for must in ("*Table 247.", "![Figure 307]", "*Figure 307.", "The analog loop was not cabled during the run"):
        if must not in old_block:
            raise SystemExit(f"plan: the old block lacks {must!r}")
    table = ["| Case | Lines, in units of $A$ | Output ring against the closed form (FS) | Input 3 against output 3 "
             "(FS) | Input 3's lines against the theory (FS) | Input 1's lines against the theory, analog loop (of "
             "the carrier) |", "|---|---|---|---|---|---|"]
    for key, case, lines in ROWS:
        if key is None:
            table.append(f"| {case} | {lines} | — | — | — | — |")
            continue
        r = n["rows"][key]
        closed = sci(r["closed"]) if key not in ("FM by a row", "AM by an input") else "its lines: " + sci(r["closed"])
        analog = sci(r["analog"]) if "analog" in r else ("its gain, " + fill("@GDB@", n) + " dB" if key == "carrier"
                                                          else "—")
        table.append(f"| {case} | {lines} | {closed} | {sci(r['loop'])} | "
                     f"{sci(r['lines']) if 'lines' in r else '—'} | {analog} |")
    blocks = [wrap(fill(P_RUN, n)), wrap(fill(P_ANALOG_TEXT, n)), wrap(TABLE_CAPTION), "\n".join(table),
              wrap(P_GATEWAY), FIGURE_LINE, wrap(fill(FIGURE_CAPTION, n))]
    return t[:start] + "\n\n".join(blocks) + "\n\n" + t[end:]


def edit_areadme(t, n):
    for name, (text, status) in ARCHIVE_ROWS.items():
        anchor = f"| `modulation/{name}` |"
        k = once(t, anchor, "archive README")
        end = t.index("\n", k)
        t = t[:k] + f"| `modulation/{name}` | {text} | {status} |" + t[end:]
    anchor = "| `modulation/notes_modulation_live.py` |"
    k = once(t, anchor, "archive README")
    end = t.index("\n", k) + 1
    name, text, status = NEW_ROW
    return t[:end] + f"| `modulation/{name}` | {text} | {status} |\n" + t[end:]


EDITS = {PLAN: edit_plan, AREADME: edit_areadme}


# ---- git ------------------------------------------------------------------------------------------------------------

def git(root, *args, env=None, inp=None):
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, env=env, input=inp)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def blob_text(root, rev, path):
    return git(root, "cat-file", "blob", f"{rev}:{path}").decode("utf-8").replace("\r\n", "\n")


def work_text(root, path):
    return (root / path).read_bytes().decode("utf-8").replace("\r\n", "\n")


def apply(root):
    n = numbers(root)
    for p, fn in EDITS.items():
        old = blob_text(root, "HEAD", p)
        raw = (root / p).read_bytes().decode("utf-8")
        if raw.replace("\r\n", "\n") != old:
            raise SystemExit(f"{p}: the working copy differs from HEAD's blob; not edited")
        new = fn(old, n)
        (root / p).write_bytes((new.replace("\n", "\r\n") if "\r\n" in raw else new).encode("utf-8"))
        print(f"{p}: {old.count(chr(10))} -> {new.count(chr(10))} lines")


def revert(root):
    n = numbers(root)
    for p, fn in EDITS.items():
        old = blob_text(root, "HEAD", p)
        raw = (root / p).read_bytes().decode("utf-8")
        if raw.replace("\r\n", "\n") != fn(old, n):
            raise SystemExit(f"{p}: the working copy is not HEAD's blob with these edits alone; not reverted")
        (root / p).write_bytes((old.replace("\n", "\r\n") if "\r\n" in raw else old).encode("utf-8"))
        print(f"{p}: back to HEAD's blob")


def commit(root):
    n = numbers(root)
    head = git(root, "rev-parse", "HEAD").decode().strip()
    if git(root, "diff", "--cached", "--name-only").strip():
        raise SystemExit("the shared index holds staged changes: stop")
    content = {}
    for p, fn in EDITS.items():
        want = fn(blob_text(root, head, p), n)
        if work_text(root, p) != want:
            raise SystemExit(f"{p}: the working copy is not HEAD's blob with these edits alone")
        content[p] = want.encode("utf-8")
    for p in NEW_FILES:
        b = (root / p).read_bytes()
        content[p] = b if p.endswith(".png") else b.decode("utf-8").replace("\r\n", "\n").encode("utf-8")
    tmp = Path(tempfile.mkdtemp()) / "index"
    env = dict(os.environ, GIT_INDEX_FILE=str(tmp))
    git(root, "read-tree", head, env=env)
    for p, data in content.items():
        blob = git(root, "hash-object", "-w", "--no-filters", "--stdin", inp=data).decode().strip()
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{p}", env=env)
    tree = git(root, "write-tree", env=env).decode().strip()
    new = git(root, "commit-tree", tree, "-p", head, inp=MESSAGE.encode("utf-8")).decode().strip()
    git(root, "update-ref", "refs/heads/main", new, head)
    print(f"main {head[:8]} -> {new[:8]}")
    git(root, "reset", "-q", "--", *content.keys())
    bad = []
    for p in content:
        work = (root / p).read_bytes()
        if not p.endswith(".png"):
            work = work.decode("utf-8").replace("\r\n", "\n").encode("utf-8")
        if work != git(root, "cat-file", "blob", f"HEAD:{p}"):
            bad.append(p)
    left = git(root, "status", "--porcelain", "--", *content.keys()).decode().strip()
    print(f"{len(content)} paths checked against HEAD's blobs, {len(bad)} differ; their status: {left or 'clean'}")
    if bad:
        raise SystemExit(f"differ: {bad}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--commit", action="store_true")
    ap.add_argument("--revert", action="store_true")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    commit(root) if a.commit else revert(root) if a.revert else apply(root)


if __name__ == "__main__":
    main()

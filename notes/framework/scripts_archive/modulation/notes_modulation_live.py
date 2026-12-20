"""The modulation's live check through an interface's loops in the notes (frontend/checks/genmod_live_check.py, run on
the Linux test computer through the E2x2 at 48 kHz):

- framework_plan.md, Section 105: the checks paragraph's sentence on Windows and Linux corrected (the last Windows run
  passed in full), and after it the live check's paragraphs: what it does, its four comparisons, the integrator's
  delay seen in the lines (Eq. 430), the run (Table 247, its numbers read from the run's log), the gateway's highest
  lines, the refusal and the analog loop left out, Figure 307, and how to run it again;
- interfaces.md, Section 42.5: a paragraph on the check;
- frontend/README.md: the check's entry after loopback_page_check.py's;
- scripts_archive/README.md: the rows of this script and of live_records.py, live_check_numbers.py,
  fig_mod_live_lines.py and genmod_live_run.sh;
- .gitignore: research_records/modulation/live_e2x2/local/.

Each shared file must equal HEAD's blob before it is edited. With --commit the edits are made again on HEAD's blobs,
each working file must equal the result, and the shared files and the new ones (the check, Figure 307's PNG and the
scripts) are committed through a temporary index with a guarded ref update; the shared index's entries for these paths
are reset and every path is compared with its committed blob. Nothing is pushed.

Run:  python notes_modulation_live.py <repository root> [--commit]"""
import argparse
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
IFACES = "notes/framework/interfaces.md"
FREADME = "frontend/README.md"
AREADME = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
SHARED = [PLAN, IFACES, FREADME, AREADME, IGNORE]
LOCAL = "notes/framework/research_records/modulation/live_e2x2/local"
LOG = LOCAL + "/genmod_live_check_48k.log"
LOG5 = LOCAL + "/genmod_live_check_48k_loop5.log"
ARCH = "notes/framework/scripts_archive/modulation/"
NEW_FILES = ["frontend/checks/genmod_live_check.py", "notes/framework/figures/framework_mod_live_lines.png",
             ARCH + "live_records.py", ARCH + "live_check_numbers.py", ARCH + "fig_mod_live_lines.py",
             ARCH + "genmod_live_run.sh", ARCH + "notes_modulation_live.py"]
WIDTH = 120
MESSAGE = ("The modulation's live check through an interface's loops: frontend/checks/genmod_live_check.py, twelve "
           "cases set over the REST route, the output ring against the closed forms, a digital loop's input against "
           "the output, the lines against the theory, an analog loop's lines over the carrier's; run on the Linux test "
           "computer through the E2x2 at 48 kHz, all 80 checks passed, the analog loop not cabled. Plan Section 105 "
           "(Eq. 430, Table 247, Figure 307; the sentence on the Windows checks corrected), interfaces.md Section 42.5, "
           "frontend/README.md, the archive's rows and scripts "
           "(scripts_archive/modulation/notes_modulation_live.py)\n")


# ---- the run's numbers ----------------------------------------------------------------------------------------------

def parse(text):
    """{check name: (value, error)} of the passed numeric checks."""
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


def numbers(root):
    text = (root / LOG).read_text(encoding="utf-8")
    text5 = (root / LOG5).read_text(encoding="utf-8")
    d = parse(text)
    nok, nfail = len(re.findall(r"(?m)^  ok ", text)), len(re.findall(r"(?m)^  FAIL ", text))
    nok5, nfail5 = len(re.findall(r"(?m)^  ok ", text5)), len(re.findall(r"(?m)^  FAIL ", text5))
    if nfail or nfail5 or "all checks passed" not in text or "all checks passed" not in text5:
        raise SystemExit("a log holds a failed check")
    m = re.search(r"output 1 sends (-?[\d.]+) dBFS \(the output ring\), input 1 hears (-?[\d.]+) dBFS", text)
    analog5 = [v for k, (v, _) in parse(text5).items() if "(the analog loop), each line over case 1's carrier" in k]
    cases = [("carrier", "carrier"), ("AM", "AM"), ("AM-SC", "AM-SC"), ("PM", "PM"), ("FM", "FM"),
             ("AM by a square", "AM by a square"), ("AM by a row", "AM by a row"), ("FM by a row", None),
             ("AM by an input", None), ("index 15", "index 15, played though warned of"), ("off", "off")]
    rows = {}
    for name, closed in cases:
        r = {"loop": pick(d, name, "input 3 against output 3")[0]}
        r["closed"] = pick(d, closed, "closed form")[0] if closed else pick(d, name, "output lines")[0]
        if name != "index 15":
            r["lines"] = pick(d, name, "input 3's lines")[0]
        rows[name] = r
    delay, delay_err = pick(d, "FM by a row", "delay")
    return {"rows": rows, "nok": nok, "nok5": nok5, "sent": m.group(1), "heard": m.group(2),
            "an5": max(analog5), "n_an5": len(analog5), "delay": delay, "delay_err": delay_err,
            "out_max": max(r["closed"] for k, r in rows.items() if k not in ("FM by a row", "AM by an input")),
            "loop_max": max(r["loop"] for r in rows.values()),
            "line_max": max(r["lines"] for r in rows.values() if "lines" in r),
            "fig_max": max(rows["FM"]["lines"], rows["FM by a row"]["lines"])}


# ---- text -----------------------------------------------------------------------------------------------------------

def atoms(par):
    """Words, keeping each inline math and code span whole."""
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
    """Greedy lines of at most width characters; no line after the first may start as a list, table or heading."""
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
    for key, value in {"@NOK@": str(n["nok"]), "@NOK5@": str(n["nok5"]), "@N_AN5@": str(n["n_an5"]),
                       "@OUTMAX@": sci(n["out_max"]), "@LOOPMAX@": sci(n["loop_max"]),
                       "@LINEMAX@": sci(n["line_max"]), "@FIGMAX@": sci(n["fig_max"]), "@AN5@": sci(n["an5"]),
                       "@SENT@": f"${n['sent']}$", "@HEARD@": f"${n['heard']}$",
                       "@DERR@": sci(n["delay_err"])}.items():
        s = s.replace(key, value)
    if "@" in re.sub(r"`[^`]*`", "", s):
        raise SystemExit(f"a placeholder left in: {s[:80]}")
    return s


CHECKS_TAIL = (" On Windows `build.ps1 -RunChecks` and on the Linux test computer `build.sh --run-checks` passed in full, as "
               "did the render and separator checks, in a headless Edge on Windows and a headless Chrome on Linux. None "
               "of these plays the modulation on an interface; the live check below does.")

P_INTRO = (r"**A live check plays the modulation through an interface's loops.** The checks above test the engine, the "
           r"gateway and the page without a sound card. `frontend/checks/genmod_live_check.py` plays the modulation through an "
           r"interface and reads it back, so that the chain a user meets is tested whole: the setting as a program "
           r"sends it, the gateway's checks and its code 88, the engine's rendering, the interface and the input. It "
           r"starts its own engine on the interface, both streams in exclusive mode, and a gateway on its own port, "
           r"sets the tones and their modulation over the REST route (`interfaces.md`, Section 39), and reads the "
           r"engine's output ring, which holds what the engine sends to the interface, and its input ring, which holds "
           r"what comes back. Its loops are the Topping E2x2's: the interface returns its USB output channels 3 to 6 to "
           r"the input channels of the same numbers digitally (`research_records/e2x2_loopback/loopback_48k.log`), and "
           r"a cable can take analog output 1 to input 1. Every frequency is a whole multiple of $u = f_s/480$, 100 Hz "
           r"at 48 kHz, and each window holds $N = 48\,000$ frames, 100 periods of $u$, so that every line falls on a "
           r"bin and a rectangular window measures it without leakage. The carrier is tone 1, $f_c = 10u$ at $-20$ "
           r"dBFS ($A = 0.1$ FS) on outputs 3 and 1; the modulating row is tone 2, $f_m = u$ at $a = 0.5$ FS on output "
           r"4, which input 4 returns for the case of a modulating input. Table 247 lists the twelve cases.")

P_COMPARE = (r"**Each case compares four things.** First, the check compares the output ring with the closed form of "
             r"the modulation at the output index $n$, sample by sample. For AM by the row's own sine that form is "
             r"$x[n] = A\big(1 + m\sin(\omega_m n + \varphi_m)\big)\sin(\omega_c n)$, with $\omega = 2\pi f/f_s$ and "
             r"the modulator's phase $\varphi_m$ at output frame 0, so the depth, both frequencies and the phase origin "
             r"the user chose are tested at once. The tolerance is $10^{-7}$ FS, since the ring holds float32, which "
             r"rounds a sample below 0.25 FS by at most $2^{-27} = 7.5 \times 10^{-9}$ FS. Second, it compares the "
             r"digital loop's input with the output ring's frames at the lag that matches best, found modulo the "
             r"signals' common period of 480 frames. The tolerance is two steps of 24 bits, "
             r"$2 \times 2^{-23} = 2.4 \times 10^{-7}$ FS, since the interface carries 24 or 32 bits in slots of 4 "
             r"bytes (`research_records/e2x2_link/usb_descriptors/e2x2_lsusb_v.txt`). Third, it compares the input's "
             r"lines with Eqs. (390) and (393): $A$ and $Am/2$ for AM by a sine, $A\,\lvert J_k(\beta)\rvert$ for PM "
             r"and FM by a sine, and $A\,m\,b_k/2$ for AM by a shape whose series has the coefficients $b_k$. Its "
             r"tolerance, $10^{-6}$ FS, lies far above the share of the 24-bit steps in one line, "
             r"$2^{-23}/\sqrt{12} \times \sqrt{2/N} = 2.2 \times 10^{-10}$ FS. Fourth, in the cases at $f_c = 10u$, "
             r"it compares each line on the analog loop's input, taken over the carrier's line in the first case, "
             r"with the same theory. Its tolerance, $10^{-3}$, leaves room above the loop's distortion of $-89$ dB and "
             r"its noise of $-106$ dBFS rms (`loopback_48k.log`). In every case the gateway's state must hold the "
             r"setting in the engine, with the band rule's warning and highest line as `interfaces.md`, Section 42.3, "
             r"defines them. `live_check_numbers.py` gives the numbers of this paragraph and the next.")

P_DELAY = (r"**The lines show the integrator's delay.** FM by another row whose signal is "
           r"$s[n] = a\sin(\omega_m n + \varphi)$ has, through the corrected integrator of Eq. (425), the phase term "
           r"$\Phi[n] = -\beta\cos\big(\omega_m (n - D) + \varphi\big) + C$, with $\beta = \Delta f\,a/f_m$, the delay "
           r"$D$ and a constant $C$ from the integrator's start. The generating function of [A20, Eq. 10.12.1] with "
           r"$t = -i\,e^{i\psi}$, for which $\tfrac{1}{2}z\big(t - t^{-1}\big) = -iz\cos\psi$, gives "
           r"$e^{-i\beta\cos\psi} = \sum_k (-i)^k J_k(\beta)\,e^{ik\psi}$, so the line at $f_c + k f_m$, referred to "
           r"output frame 0, is proportional to $(-i)^k J_k(\beta)\,e^{ik(\varphi - \omega_m D)}$ with a factor common "
           r"to all lines. Since $J_{-1}(\beta) = -J_1(\beta)$, the ratio of the first two lines holds the delay alone:")

EQ_DELAY = (r"$$" "\n"
            r"\frac{c_{1}}{c_{-1}} = e^{2i(\varphi - \omega_m D)}, \qquad "
            r"D = \frac{\varphi - \tfrac{1}{2}\arg\left(c_{1}/c_{-1}\right)}{\omega_m}, \tag{430}" "\n"
            r"$$")

P_DELAY2 = (r"with $c_k$ the complex amplitude of the line at $f_c + k f_m$ referred to output frame 0, "
            r"$\omega_m = 2\pi f_m/f_s$ in radians per frame, and $\arg$ in $(-\pi, \pi]$, which gives $D$ while "
            r"$\lvert\varphi - \omega_m D\rvert < \pi/2$. In the check $\varphi = 0$, tone 2's phase at output frame "
            r"0, and $\omega_m = 2\pi/480 = 0.013090$ rad per frame, so a delay of 15 frames gives "
            r"$\arg(c_1/c_{-1}) = -2 \times 0.013090 \times 15 = -0.3927$ rad. The run measured $D = 15$ frames to "
            r"@DERR@ of a frame.")

P_RUN = (r"**Every check passed through the E2x2's digital loops.** On the Linux test computer the check ran through "
         r"the E2x2 at 48 kHz in exclusive mode, from a "
         r"release build of main in a scratch home folder "
         r"(`scripts_archive/modulation/genmod_live_run.sh`), and all @NOK@ checks passed (Table 247; "
         r"`research_records/modulation/live_e2x2/local/genmod_live_check_48k.log`). The output ring matched the "
         r"closed forms within @OUTMAX@ FS, the rounding of float32. The digital loop returned every sample within "
         r"@LOOPMAX@ FS of what the engine sent, less than half a step of 24 bits "
         r"($2^{-24} = 5.96 \times 10^{-8}$ FS), so it returns each sample rounded to 24 bits and otherwise "
         r"unchanged. Every line on the input lay within @LINEMAX@ FS of "
         r"the theory, down to FM's $J_7(2)$ at $-75.1$ dBc (Figure 307), and FM by another row was 15 frames late, "
         r"as Eq. (425) gives.")

TABLE_CAPTION = (r"*Table 247. The cases of the modulation's live check through the E2x2 at 48 kHz, with the lines of "
                 r"each in units of the carrier's level $A$ (carrier $f_c$ = 1 kHz at $-20$ dBFS, $f_m$ = 100 Hz "
                 r"unless given) and the largest differences measured, in FS: the output ring against the closed form "
                 r"(for cases 8 and 9, its lines against the theory), the digital loop's input 3 against output 3, and "
                 r"input 3's lines against the theory. From "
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

P_GATEWAY = (r"The gateway's highest lines followed the Bessel orders, as in Table 229: 1100 Hz for AM by a sine, 1700 Hz "
             r"for PM with $\beta = 1$ (order 7: $\lvert J_7(1)\rvert = 1.5 \times 10^{-6}$, while "
             r"$\lvert J_8(1)\rvert = 9.4 \times 10^{-8}$ lies below the floor of $10^{-7}$), 2000 Hz for FM with "
             r"$\beta = 2$ (order 10), 21 000 Hz for the square's ninth harmonic, and 31 000 Hz for FM with an index "
             r"of 15 at 1 kHz (order 30, $\lvert J_{30}(15)\rvert = 1.04 \times 10^{-7}$), which gave the warning "
             r'"lines above -140 dBc reach 31000 Hz, beyond 0.45 fs (21600 Hz): they fold back"'
             r" while the setting played as set. Tone 2 modulated by tone 1 while tone 1 took tone 2 was refused, "
             r'"refused: rows modulate each other in a loop"'
             r", and tone 1's setting stayed in the engine. The analog loop was not "
             r"cabled during the run: output 1 sent the carrier at @SENT@ dBFS by the output ring and input 1 heard "
             r"@HEARD@ dBFS, so the check left the analog comparisons out and said why. A second run gave the analog "
             r"loop's part to output 5, which the interface returns digitally, to try that part of the check: all "
             r"@NOK5@ checks passed, the @N_AN5@ comparisons of lines over the carrier's within @AN5@ of the theory "
             r"(`genmod_live_check_48k_loop5.log`). The converters' path remains to be measured with the cable in.")

FIGURE = (r"![Figure 307](figures/framework_mod_live_lines.png)" "\n\n" +
          r"*Figure 307. The lines of a frequency modulation played through the E2x2's digital loop (USB output 3 "
          r"returned to input 3) at 48 kHz in exclusive mode, by the row's own sine (dots, case 5) and by another row "
          r"(crosses, case 8), each with $\Delta f$ = 200 Hz at $f_m$ = 100 Hz on a carrier of 1 kHz at $-20$ dBFS, "
          r"against $A\,\lvert J_k(2)\rvert$ (circles): every line within @FIGMAX@ FS of the theory, down to $-75.1$ "
          r"dBc (`scripts_archive/modulation/fig_mod_live_lines.py`, from the lines the check saved).*")

P_AGAIN = (r"**The check runs again with one command.** `python frontend/checks/genmod_live_check.py` runs it with the "
           r"E2x2's loops "
           r"(`--device E2x2 --rate 48000 --carrier-loop 3 --modulator-loop 4 --analog-loop 1 --dbfs -20 --settle "
           r"0.5`); the options name another interface's loops, `--analog-loop 0` leaves the analog part out, and "
           r"`--save FILE` writes the lines measured. It refuses to start while another engine runs, plays on the "
           r"loops' outputs for about half a minute, and tries the exclusive opening three times, since a mixer such "
           r"as PipeWire may hold an idle device for a few seconds after another program closed it. On Windows the "
           r"E2x2's driver offers stereo devices only (Section 70.5), so its digital loops are reached on Linux. The "
           r"Linux end-to-end suite (`scripts_archive/linux_port/e2e_suite_linux.sh`) runs every `*_check.py` and so "
           r"this check too; it was run alone here, not yet in the suite.")

P_IFACES = (r"`frontend/checks/genmod_live_check.py` plays the modulation through an interface's loops and reads it "
            r"back (framework_plan.md, Section 105). It starts its own engine on the interface in exclusive mode "
            r"(`--device`, E2x2 by default, at `--rate`, 48 kHz) and a gateway on its own port (`--port`, 8794), sets "
            r"the tones and the modulation over `POST /api/v1/message`, and reads the engine's output and input rings "
            r"through `scm_client`. Its twelve cases are AM, AM with the carrier suppressed, PM and FM by the row's own sine, "
            r"AM by its own square, AM and FM by another row, AM by an input, the band rule's warning, a loop refused "
            r"and the modulation switched off. Each compares the output ring with the closed form at the output index "
            r"within $10^{-7}$ FS, a digital loop's input (`--carrier-loop`, 3) with the output within two steps of 24 "
            r"bits, the input's lines with the theory within $10^{-6}$ FS, and, through an analog loop "
            r"(`--analog-loop`, 1; 0 for none), each line over the carrier's within $10^{-3}$; the gateway's state "
            r"must hold each setting in the engine with its warning and highest line. `--modulator-loop` (4) names a "
            r"second digital loop for the modulating row and the input case, and `--save FILE` writes the lines "
            r"measured.")

README_BLOCK = (r"`frontend/checks/genmod_live_check.py` checks the generator's modulation through an interface's loops "
                r"(interfaces note, Section 42.5; framework_plan.md, Section 105): it starts the engine on the "
                r"interface in exclusive mode and the gateway, sets tones and their modulation over the REST route, and "
                r"compares the engine's output ring with the closed form of each modulation, a digital loop's input "
                r"with the output, and the input's lines with the theory; through an analog loop it compares each line "
                r"over the carrier's. The E2x2 returns its USB outputs 3 to 6 to the inputs of the same numbers "
                r"digitally; on Windows its driver offers stereo devices only, so the check runs on Linux there. It "
                r"refuses to start while another engine runs and plays sound on the loops' outputs:")

README_CODE = ("```\n"
               "python frontend/checks/genmod_live_check.py\n"
               "python frontend/checks/genmod_live_check.py --device E2x2 --rate 48000 --carrier-loop 3 "
               "--modulator-loop 4 --analog-loop 1 --save lines.json\n"
               "```")

ARCHIVE_ROWS = [
    ("live_records.py", r"Copies the live check's two logs and its saved lines from the folder they were fetched into, "
     r"into `../research_records/modulation/live_e2x2/local/` (git-ignored), the test computer's paths replaced by "
     r"placeholders (plan Section 105). Argument: that folder.", "Current"),
    ("live_check_numbers.py", r"The numbers plan Section 105 quotes for the live check: the highest lines at or above "
     r"$-140$ dBc of its cases, the 24-bit step and the float32 rounding behind its tolerances, and the phase that a "
     r"delay of 15 frames gives the first lines of FM by a row (Eq. 430). Output in "
     r"`../research_records/modulation/live_e2x2/local/live_check_numbers_output.txt`.", "Current"),
    ("fig_mod_live_lines.py", r"Plan Figure 307: the lines of FM by the own sine and by another row through the "
     r"E2x2's digital loop against $A\,\lvert J_k(2)\rvert$, from the check's saved lines; the PDF in the same local "
     r"folder.", "Current"),
    ("genmod_live_run.sh", r"The live check as run on the Linux test computer: a release build of an exported tree "
     r"(LF endings: `git -c core.autocrlf=false -c core.eol=lf archive`) in a scratch HOME, then "
     r"`frontend/checks/genmod_live_check.py` on the E2x2 twice, with the analog loop asked for on output 1 and with "
     r"output 5's digital loop standing in for it. Argument: the work folder.", "Current"),
    ("notes_modulation_live.py", r"Plan Section 105's paragraphs on the live check (Eq. 430, Table 247 from the run's "
     r"log, Figure 307) and its corrected sentence on the Windows checks; `interfaces.md` Section 42.5's paragraph; "
     r"`frontend/README.md`'s entry; these rows; the `.gitignore` line of the records' local folder; with `--commit`, "
     r"their commit and the new files' through a temporary index. Argument: the repository root.", "Historical"),
]


def once(t, old, name):
    if t.count(old) != 1:
        raise SystemExit(f"{name}: expected one occurrence of {old[:80]!r}, found {t.count(old)}")
    return t.index(old)


def edit_plan(t, n):
    for used in (r"\tag{430}", "Table 247.", "Figure 307"):
        if used in t:
            raise SystemExit(f"plan: {used} is already used")
    if re.search(r"\\tag\{(43\d|4[4-9]\d|[5-9]\d\d)\}", t) or r"\tag{429}" not in t:
        raise SystemExit("plan: Eq. 429 is not the highest equation")
    if t.rfind("\n## ") != t.index("\n## 105. "):
        raise SystemExit("plan: Section 105 is not the last section")
    start = once(t, "\n**The checks.** `mod_checks` (12 groups", "plan") + 1
    old_tail = ("pass. On Windows every check\nprogram passed but `engine_link_check`, `rec_trigger_check` and "
                "`recorder_check`, which could not make the engine's\ndirectory while another session's engine held it; "
                "on the Linux test computer `build.sh --run-checks` passed in full,\nthose three included, and so did the "
                "render and separator checks in a headless Chrome. No modulation was played on an\ninterface.\n")
    k = once(t, old_tail, "plan")
    if not t[k + len(old_tail):].strip() == "" or k < start:
        raise SystemExit("plan: the checks paragraph is not the plan's end")
    line_start = t.rfind("\n", 0, k) + 1  # the line holding "separator) pass."
    tail = t[line_start:k] + "pass." + CHECKS_TAIL
    head = t[:line_start]
    table = ["| Case | Lines, in units of $A$ | Output ring against the closed form (FS) | Input 3 against output 3 "
             "(FS) | Input 3's lines against the theory (FS) |", "|---|---|---|---|---|"]
    for key, case, lines in ROWS:
        if key is None:
            table.append(f"| {case} | {lines} | — | — | — |")
            continue
        r = n["rows"][key]
        closed = sci(r["closed"]) if key not in ("FM by a row", "AM by an input") else "its lines: " + sci(r["closed"])
        table.append(f"| {case} | {lines} | {closed} | {sci(r['loop'])} | {sci(r['lines']) if 'lines' in r else '—'} |")
    blocks = [wrap(tail), wrap(P_INTRO), wrap(P_COMPARE), wrap(P_DELAY), EQ_DELAY, wrap(fill(P_DELAY2, n)),
              wrap(fill(P_RUN, n)), wrap(TABLE_CAPTION), "\n".join(table), wrap(fill(P_GATEWAY, n)),
              fill(FIGURE.split("\n\n")[0], n), wrap(fill(FIGURE.split("\n\n")[1], n)), wrap(P_AGAIN)]
    return head + "\n\n".join(blocks) + "\n"


def edit_ifaces(t, n):
    anchor = "`notes/framework/scripts_archive/splitter/splitter_check.py`: the Generator page's separator.\n\n## References"
    k = once(t, anchor, "interfaces")
    cut = k + anchor.index("\n\n## References")
    return t[:cut] + "\n\n" + wrap(P_IFACES) + t[cut:]


def edit_freadme(t, n):
    anchor = "`frontend/checks/loopback_slip_test.py` counts how often"
    k = once(t, anchor, "frontend README")
    return t[:k] + wrap(README_BLOCK) + "\n\n" + README_CODE + "\n\n" + t[k:]


def edit_areadme(t, n):
    anchor = "| `modulation/commit_renumber_section105.py` |"
    k = once(t, anchor, "archive README")
    end = t.index("\n", k) + 1
    rows = "".join(f"| `modulation/{name}` | {text} | {status} |\n" for name, text, status in ARCHIVE_ROWS)
    return t[:end] + rows + t[end:]


def edit_ignore(t, n):
    anchor = "notes/framework/research_records/cross_review/local/\n"
    k = once(t, anchor, ".gitignore") + len(anchor)
    return t[:k] + "notes/framework/research_records/modulation/live_e2x2/local/\n" + t[k:]


EDITS = {PLAN: edit_plan, IFACES: edit_ifaces, FREADME: edit_freadme, AREADME: edit_areadme, IGNORE: edit_ignore}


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
    """Each shared file back to HEAD's blob, only where it holds HEAD's blob with these edits alone."""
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
    for p, data in content.items():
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
    ap.add_argument("--revert", action="store_true", help="undo the working tree's edits made by this script")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    commit(root) if a.commit else revert(root) if a.revert else apply(root)


if __name__ == "__main__":
    main()

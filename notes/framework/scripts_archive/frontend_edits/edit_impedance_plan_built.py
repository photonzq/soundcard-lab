"""Records in notes/framework/impedance_plan.md that steps I1 to I5 are built: the introduction's status, Section 9.1
(what was built, where it differs from the plan, what is checked and what is not), and Section 10 (the owner's ratio
window and coherence limit; the flag limits and the step checks still open, with their starting settings).

    python edit_impedance_plan_built.py <path to impedance_plan.md>"""
import sys
from pathlib import Path

p = Path(sys.argv[1])
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {old[:80]!r}")
    s = s.replace(old, new)


rep("the results, the software and an order of work. Nothing here is built yet; the decisions still open are in Section 10.",
    "the results, the software and an order of work. Steps I1 to I5 of the order of work are built (Section 9.1); the "
    "decisions still open are in Section 10.")

sec91 = """calibration must be repeated, and replaces the case of Figure 10 by a measured value.

### 9.1 Steps I1 to I5 as built

The formulas, the page, the calibration, the spot mode and the files are built: `frontend/scm_client/impedance.py`,
`frontend/scm_client/impedanceweb.py`, `frontend/web/impedance.html`, `impedance.js` and `impedance.css`, with the
equations written by `frontend/tools/make_impedance_equations.js`; `interfaces.md`, Section 13.1, gives the messages,
the routes and the file of a calibration set. The build differs from the sections above in five points.

- **A skipped step's stand-in, with the other steps measured.** Table 3 gives the stand-in; the steps that are used
  then solve for their own parameters with it in place. Every combination has a closed form except one: in the series
  mode with the open skipped and the short and the load used, $R'$ solves a quadratic,
  $Z_\\mathrm{std}\\,w_s w_l\\,a^2 - \\left[Z_\\mathrm{std}\\,Y (w_s + w_l) + (w_s - w_l)\\right] a + Z_\\mathrm{std}\\,Y^2 = 0$ with
  $a = 1/R'$ and $Y = 1/R_\\mathrm{in2}$, and the root nearer $1/R$ as entered is taken.
- **The checks of Section 5.7 warn instead of refusing.** A step whose parameter lies outside its expected size is kept
  and used, and its line on the page says why it is doubtful. Only the swap check of Section 5.6 refuses a step.
- **The near-standard flag** is set when $|Z|$ is within a factor of the short's $|Z_L|$, or, in the shunt mode, of the
  open's $1/|Y_p|$. A first form, the distance to the open's or the short's reading relative to the distance between
  them, flagged a 20 Ω loudspeaker as near the open, because a short lead of 0.12 Ω makes that distance large. In the
  series mode the input-loading flag covers the open side.
- **The spot mode corrects the ratio, not $Z/R$.** Demodulator 7 on $U_2$ with its ratio to demodulator 8 on $U_1$ gives
  $H_m$, which goes through the same correction as a sweep point, so that the calibration applies to the spot reading.
  Section 2 proposed the demodulator on $U_1 - U_2$, which gives $Z/R$ directly but cannot take the thru.
- **The FRA page's code is not shared yet.** The impedance page has a script of its own and shares the plots
  (`plot.js`) and the header with the other pages; moving the FRA page's run control into a module both pages load is
  left for later.

**What is checked.** `frontend/checks/impedance_check.py` recovers simulated devices from 0.1 Ω to 1 MΩ to below
$10^{-9}$ in both modes, with every element of Figure 6, for all 32 combinations of skipped steps on fixtures whose
skipped elements equal their stand-ins; it checks a skipped short's error against its prediction, the interpolation,
Eq. (27), the swap check, the flags and the files. `impedance_service_check.py` runs the gateway's side without the
engine: the commands, the steps from simulated stepped sines, the refusal of a swapped step, the sets saved, loaded and
imported, the files and the spot mode. `impedance_page_render_check.py` renders the page in a headless Edge against a
simulated fixture. **Not checked yet:** nothing has been measured with the engine and a real fixture, so the conditions
of Table 4 that name real parts, a meter, REW or LIMP are open, and so is the drift measurement above.

"""
rep("calibration must be repeated, and replaces the case of Figure 10 by a measured value.\n\n", sec91)

rep("warning for each (Section 8.1). Still open:",
    "warning for each (Section 8.1); the ratio window is LIMP's, $|Z|/R$ from 0.01 to 100, and the coherence limit is "
    "0.9; the first version is steps I1 to I5 of Table 4. Still open:")

rep("""3. **Flag limits.** Each flag of Section 7 needs a limit, a software setting with these consequences:
   - **Ratio window:** a narrow window of $|Z|/R$ (0.18 to 5.7, as Red Pitaya's) flags points whose error Figure 10 shows
     still small; a wide one (0.01 to 100, as LIMP's) lets points dominated by drift pass unflagged.
   - **Coherence:** a strict limit (0.99) flags points near the noise of a loudspeaker in a noisy room; a loose one
     (0.9) passes them.
   - **Suppression, correction size, distance to the standards and input 2's loading:** the same trade, between flagging
     usable points and passing doubtful ones.""",
    """3. **The other flag limits.** The build runs with starting settings (`LIMITS` in `impedance.py`), each a trade
   between flagging usable points and passing doubtful ones:
   - **Suppression:** $Q$ or $D$ above 10 flags the representation's values; a lower limit flags more lossy parts.
   - **Strong compensation:** $|Z - Z_m|/|Z|$ above 0.5; a lower limit flags every point the leads or the strays
     change noticeably.
   - **Near a standard:** $|Z|$ within a factor 10 of the short's $|Z_L|$ (or of the open's $1/|Y_p|$ in the shunt
     mode); a larger factor flags more of the low (or high) end.
   - **Input loading (series mode):** $|Z|\\,|Y_\\mathrm{sh}|$ above 0.1.
   - **Band edge:** below 20 Hz, and above 0.4 of the sample rate; the inputs' measured high-pass corner would replace
     the first.
4. **The checks of each step (Section 5.7).** Whether a step outside its expected size is refused, as the plan said, or
   kept with a warning, as built; and the expected sizes, now starting settings (`CHECKS` in `impedance.py`): the thru
   within 2 dB, the open's input resistance within a factor 3 of the stated one (series mode), $|Z_L|$ below 1 Ω, $R'$
   within 5 % of $R$ (series mode) or within 30 % of $R \\parallel R_\\mathrm{in2}$ (shunt mode).""")
rep("4. **Thiele–Small parameters** in the first version or later.",
    "5. **Thiele–Small parameters** (step I6), and the options of item 1 (step I7).")

out = s.replace("\n", "\r\n") if crlf else s
p.write_bytes(out.encode("utf-8"))
print(f"{p}: {len(raw)} -> {len(out)} characters")

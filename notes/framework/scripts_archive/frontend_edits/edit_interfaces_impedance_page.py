"""Adds the impedance page to notes/framework/interfaces.md: Section 13.1 (the page, its messages, routes, calibration
sets and the use of lock-in demodulators 7 and 8), the `impedance` view, the page-to-gateway `impedance` message, the
state's `impedance` row and the three gateway-to-page messages. Hash-free anchor edits: each anchor must occur once.

    python edit_interfaces_impedance_page.py <path to interfaces.md>"""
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


# Section 8: the page's address
rep("the lock-in page at `/lockin` (Section 16.5), the accent",
    "the lock-in page at `/lockin` (Section 16.5), the impedance page at `/impedance` (Section 13.1), the accent")

# the views message
rep("| `views` | `scope`, `spectrum`, `spectrogram`, `out_scope`, `out_spectrum`, `lockin`, `meters` (true or false): the "
    "traces this page shows; the gateway sends a page only these. A new page starts with the first three; `out_scope`, "
    "`out_spectrum`, `lockin` and `meters` are sent only to a page that asks for them,",
    "| `views` | `scope`, `spectrum`, `spectrogram`, `out_scope`, `out_spectrum`, `lockin`, `meters`, `impedance` (true or "
    "false): the traces this page shows; the gateway sends a page only these. A new page starts with the first three; "
    "`out_scope`, `out_spectrum`, `lockin`, `meters` and `impedance` are sent only to a page that asks for them,")

# the page's message, after the counters row (the last row of the page-to-gateway table)
anchor = "\n\n**Gateway to page**: text messages (JSON) and binary messages for traces."
i = s.index(anchor)
row = ("\n| `impedance` | the impedance page (Section 13.1), `action`: `settings` with any of `mode` (`series` or `shunt`), "
       "`u1`, `u2` (the inputs read as $U_1$ and $U_2$, from 0), `input_type` (`mic`, `line` or `instrument`), `outputs` "
       "(mask), `dbfs`, `low_hz`, `high_hz`, `points` (2 to 127), `settle_ms`, `dwell_ms`, `r` and `std` (the reference "
       "resistor and the load standard: `ohm`, `extra` (`none`, `c` or `l`), `c_pf`, `l_nh`), `skip` (`thru`, `open`, "
       "`short`, `load`: true to skip), `interp` (`linear` or `pchip`), `spot_hz`, `spot_tau`; `measure` with `role` "
       "(`thru`, `open`, `short`, `load` or `device`): a stepped sine, code 70; `cancel` (code 71); `clear` with `role`; "
       "`spot_start` (with the settings) and `spot_stop`; `set_save` with `name` and `comment`; `set_load` with `name` "
       "and `keep_thru`; `set_delete` with `name`; `set_import` with `data` (a set as exported) and `name` |")
s = s[:i] + row + s[i:]

# the state row: the impedance field, before the devices field's sentence ends the row
rep("`meters_message` and `meters_interval` (the `meters` row), `devices` (",
    "`meters_message` and `meters_interval` (the `meters` row), `impedance` (Section 13.1: `cfg`, the settings of the "
    "`impedance` message with `set_name` and `set_comment`; `steps`, per step `measured`, `skipped`, `measured_at`, "
    "`points`, `f_lo`, `f_hi`, `found` (its parameter at 1 kHz), `check` (why it lies outside its expected size, or "
    "empty), `differs` (the settings it was measured with that differ from the present ones); `used` (the steps in the "
    "correction); `pending` (the role of the sweep running, or null); `device` (`measured_at`, `run`, `differs`); "
    "`spot` (`on`, `message`, `demods`); `sets` (`name`, `comment`, `saved_at`, `mode`, `steps`); `message`, `level`; "
    "`input_types` and `limits`), `devices` (")

# the gateway's messages, after the lock-in row
anchor2 = ("The gateway stores a setting only when the engine accepts it; a refused one leaves the settings in force and "
           "its reply says so |\n")
i = s.index(anchor2) + len(anchor2)
rows = ("| `impedance_result` | after a sweep of the device, a change of a setting or of a step, and to a page that newly "
        "shows the `impedance` view | `run`, `measured_at`, `mode`, `r`, `std`, `used`, `skipped`, `set_name`, `f`, `z_re`, "
        "`z_im` (the corrected impedance), `raw_re`, `raw_im` (Eq. 1 or 2 of impedance_plan.md with $R$ as entered), "
        "`h_re`, `h_im` (the measured ratio), `coherence`, `flags` (bits, `flag_names` names them), `rep` (the quantities "
        "of the plan's Eq. 27: `abs`, `phase_deg`, `rs`, `xs`, `cs`, `ls`, `gp`, `bp`, `cp`, `lp`, `rp`, `q`, `d`), "
        "`params` (real and imaginary parts of `r_eff`, `y`, `z_l`, `h_thru` per frequency); `f` is empty without a sweep |\n"
        "| `impedance_status` | when the FRA's status changes, to pages that show the `impedance` view | the fields of "
        "`fra_status` and `role`, the step or the device the run measures for this page (null for a run of the FRA page) |\n"
        "| `impedance_spot` | with each lock-in snapshot while the spot mode runs | `freq_hz`, `settled`, `overload`, "
        "`ref_missing`, `now` and `mean` (the quantities of Eq. 27 from the latest ratio and from its mean over the "
        "statistics window), `z_re`, `z_im`, `spread_ohm` (the ratio's standard deviation carried to $Z$ to first order), "
        "`window_s`, `flags`, `used`, `time` |\n")
s = s[:i] + rows + s[i:]

# Section 13.1, before Section 14
sec = """### 13.1 The impedance page

The page at `/impedance` measures a two-terminal device behind a reference resistor $R$ with input $U_1$ on the driven
end and input $U_2$ on the node between $R$ and the device (impedance_plan.md, Sections 1 and 5). The gateway does every
computation, in `scm_client/impedance.py` (the formulas: Eqs. 1, 2, 5 to 12, 27 to 30, the stand-ins of Table 3, the
interpolation, the flags, the swap check, the checks of each step, the CSV and ZMA text) and `scm_client/impedanceweb.py`
(the service: settings, steps, sets, routes); the page shows the results and sends the `impedance` messages of Section 8.

- **Sweeps.** Each calibration step (thru, open, short, load) and the device is a two-channel stepped sine, command 70,
  with $U_1$ as the reference, $U_2$ as the response and normalization off, so that $H_1 = U_2/U_1$. The gateway polls
  the `fra` slot while a page shows the `fra` or the `impedance` view, and takes a result whose run it started from the
  impedance page. A step is stored with the settings it was measured with: the sample rate, the input device, $U_1$,
  $U_2$, input 2's type, the mode and $R$. The page marks a step whose settings differ from the present ones; it is
  kept and used. An open or a short whose $|H|$ is on the wrong side of the other's (the plan's Section 5.6) is
  refused with the reason.
- **The correction.** A step is used when it is measured and not skipped; the stand-ins of the plan's Table 3 take the
  place of the others, and the page shows the equation (Eq. 28 or 29) with their terms greyed. The 32 equations, the
  symbols' definitions and the warnings are MathML written once by `frontend/tools/make_impedance_equations.js` with
  KaTeX into `frontend/web/impedance_equations.js`; the page loads no KaTeX. The steps are interpolated onto the
  device's frequencies in $\\log f$, linearly or by PCHIP; a frequency outside a used step's range is flagged.
- **The spot mode.** The gateway sets tone 1 (tone 0 of the engine) on the outputs chosen and lock-in demodulators 7
  and 8: 8 on $U_1$, 7 on $U_2$ with its ratio to 8, both on the generator tone with the phase offset 0. Each lock-in
  snapshot's demodulator 7 is then $H_m$, corrected as a sweep point at the tone's frequency and sent as
  `impedance_spot`. Stopping turns both demodulators off and the tone off, unless it played before the spot mode
  started. The lock-in page shows demodulators 7 and 8 while the spot mode runs.
- **Calibration sets.** A set is a JSON file `impedance_sets/<name>.json` in the data folder: `format`
  (`soundcard-impedance-calibration`), `version` (1), `name`, `comment`, `saved_at`, `settings` (the present settings
  when saved), `cfg` (the mode, the inputs, the input type, the outputs, the level, the sweep, `r`, `std`, `skip`,
  `interp`) and `steps` (per step null, or `f`, `re`, `im`, `coherence`, `measured_at`, `settings`, `run`). Names are
  letters, digits, spaces, dots, dashes and underscores, up to 60 characters.
- **Routes.** `GET /impedance` (the page), `/impedance/result.csv` (the corrected sweep with every quantity of Eq. 27,
  the coherence, the flags and $H_m$, after comment lines naming the run, the mode, $R$, the standard, the set and the
  skipped steps), `/impedance/result.zma` (frequency, $|Z|$ and phase), `/impedance/sets/{name}.json` (a saved set)
  and `/impedance/set/current.json` (the present steps as a set). The Files page's snapshots carry the corrected sweep
  as the trace `impedance`, its title naming the set and the skipped steps.
- **Flags.** The bits are 1 ratio ($|Z|/R$ outside 0.01 to 100, the owner's choice), 2 no signal, 4 coherence
  ($\\gamma^2$ below 0.9, the owner's choice), 8 suppression ($Q$ or $D$ above 10: the representation's values, not
  $|Z|$), 16 strong compensation ($|Z - Z_m|/|Z|$ above 0.5), 32 near a standard ($|Z|$ below 10 times the short's
  $|Z_L|$, or in the shunt mode $|Z|\\,|Y_p|$ above 0.1), 64 input loading (series mode, $|Z|\\,|Y_\\mathrm{sh}|$ above
  0.1), 128 band edge (below 20 Hz or above 0.4 of the sample rate), 256 outside the calibration, 512 negative
  resistance. Every limit but the first two is a starting setting that the owner has not decided (`LIMITS` in
  `impedance.py`).

"""
rep("## 14. Requests from the front end to the engine: averaging and the cross-spectrum", sec +
    "## 14. Requests from the front end to the engine: averaging and the cross-spectrum")

out = s.replace("\n", "\r\n") if crlf else s
p.write_bytes(out.encode("utf-8"))
print(f"{p}: {len(raw)} -> {len(out)} characters")

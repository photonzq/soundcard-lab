"""The notes of the Time response four times as finely, as built (framework_plan.md, Section 180): plan 180.5 appended;
interfaces.md's `fra` row, a `fra_time` row and Section 13.15 (the time_response message, which the interface had not
listed); the manual's Chapters 9, 23 and 24, a bibliography entry for the section of Smith's book on zero padding, and
the source map's rows; and the scripts' index. With --commit and a message file, these and the code of
edit_time_interp.py are committed on main through a temporary index together with this folder's two edit scripts.

The committed text of each file is HEAD's text (git show HEAD:<path>) with the hunks alone, never the working file,
which other sessions may be editing and which git can read stale in the Drive checkout. A working file is written only
when it holds HEAD's text (or the result already); when it holds other changes, the hunks are applied to it as it
stands if each anchor occurs there once, else it is left alone and said so. Every new line of prose is at most 120
characters. Main is moved only if it is still the HEAD read; the shared index's entries for these paths are then set to
the new blobs, and the committed blobs are read back. Git is given the bytes on its standard input.

Usage, from anywhere:
    python edit_time_interp_notes.py <repository root> [--check | --write | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import edit_time_interp  # noqa: E402  (the code's hunks)

PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"
CH9 = "notes/manual/ch09_fra_page.md"
CH23 = "notes/manual/ch23_frequency_response.md"
CH24 = "notes/manual/ch24_curve_fit.md"
BIB = "notes/manual/references.bib"
MAP = "notes/manual/source_map.md"
INDEX = "notes/framework/scripts_archive/README.md"
FOLDER = "notes/framework/scripts_archive/time_interp"
SCRIPTS = [f"{FOLDER}/edit_time_interp.py", f"{FOLDER}/edit_time_interp_notes.py"]

SECTION_180_5 = r'''
### 180.5 As built: the Time response panel alone, way (a) for the newest impulse, 4000 points for a fit

The user chose way (a) for the newest impulse and added that only the Time response panel changes: the Impulse response
panel above it keeps drawing the impulse's samples as measured, through code of its own (`drawImpulse`,
`frontend/web/fra.js`) that nothing here touches.

- *The inverse transform* (`fra_time_from_response`, `gateway/src/fra_calc.cpp`) pads the half spectrum with zeros to
  four times its length as Eq. 579 does, the bin at $f_s/2$ halved, and inverse-transforms $4N$ points. Its window, its
  peak, its rise time and its overshoot are counted at $4 f_s$, and the cap on the points sent is 4096 times the factor.
  The request's `oversample`, 4 by default and at most 8, sets the factor; the page sends none.
- *The newest impulse* (`fra_time_from_impulse`, the same file) is asked for by the page in a third mode of the
  `time_response` message, `measured`, with the run, its origin, the window and the units' ratio. The gateway answers
  from the impulse it keeps for the gate, or refuses with "The impulse response is no longer available." when it keeps
  another run's. The stretch around the window is the window with a margin of its own length, but at least 1024
  samples, on either side, rounded up to a power of two of at least 2048. It is at most $2^{18}$ samples, its margins
  shrinking for a longer window, and a window that leaves less than 1024 samples of margin comes as measured. The page
  keys its cache by a count of the impulses it has shown, so that a later partial average of the same run is asked for
  again, and no longer sums the samples itself (`timeDirectFromImpulse` removed). The panel's line shows the final value
  for the step and no peak for the impulse, as before.
- *A curve fit's model* is asked for at 4000 points (`TIME_FIT_POINTS` in `fra.js`).
- *The panel's information bubble* says that the measured curves come four times as finely, the spectrum padded with
  zeros, that the Impulse response panel shows the samples as measured, and that a fit is drawn at 4000 points. Its
  first item now also names impulse measurements other than the newest, which the inverse transform has always served.
- *The interface*: interfaces.md Section 13.15 describes the `time_response` message and its reply `fra_time` in their
  three modes, which the interface had not listed before. The manual's Chapters 9, 23 and 24 say how the curves are
  sampled, and Chapter 23 cites the section of Smith's book on zero padding.

**Checked.** `gateway/checks/fra_check.cpp` gained 23 checks, and all its 335 pass. Eq. 579 holds for an RC low-pass
measured from 10 Hz to 10 kHz: every fourth sample of the padded transform equals the unpadded one's to
$1.5 \times 10^{-16}$ of the peak, and the padded transform at 48 kHz equals the unpadded one at 192 kHz sample for
sample, as it must when the taper ends below a quarter of the rate. For the measured mode, a Gaussian pulse of
$\sigma = 4$ samples gives every fourth point equal to a measured sample to $1.1 \times 10^{-16}$, the points between
equal to the pulse to $3.0 \times 10^{-8}$, the rounding of its float samples, and the step's final value 14.179631
against $2\sigma\sqrt{\pi} = 14.179631$ with the ratio 2. The handler answers the mode for the run it keeps and refuses
another. The earlier checks of the RC response at 1 and 5 ms still pass. `frontend/checks/fra_page_check.js` passes its
585 checks, and `fra_time_render_check.py`, which draws the panel in a headless browser with the compiled gateway's
replies, passes: the measured step's overshoot reads 44.3 % against the fit's exact 44.4 %. The gateway built with no
compiler warning. Not checked: the measured mode on a real impulse measurement in the program.
'''

SECTION_13_15 = r'''### 13.15 The time response: impulse and step, four times as finely

The FRA page's Time response panel asks the gateway for each of its curves with the `fra` message's action
`time_response`, and the gateway answers only the page that asked, with `fra_time`, computed with its lock released
(`gateway/src/fra.cpp`). The page chooses an `id` per curve, which the reply returns. There are three modes:

- `ifft`, the default, for a stepped sine, an impulse measurement other than the newest and a curve relative to the
  reference: `f`, `mag_db` and `phase_deg` (wrapped or not), `sample_rate`, `dc_hold` (true by default: the lowest
  point's gain held down to 0 Hz; false: tapered to 0) and `pre_ms` and `post_ms`, the window from `pre_ms` before
  $t = 0$ to `post_ms` after it. The gateway interpolates the response onto the uniform grid of an inverse transform and
  pads the spectrum with zeros to four times its length before transforming, so that the samples come at four times
  the rate (framework_plan.md, Sections 180.1 and 180.2; `fra_time_from_response`, `gateway/src/fra_calc.cpp`).
- `measured`, for the newest impulse measurement: `run`, `at_peak` (true: the window about the peak; false: about
  $t = 0$), `pre_ms`, `post_ms` and `ratio` (the units' scale the page applies, 1 by default). The gateway cuts the
  window from the impulse it keeps for the gate and makes it four times as fine by padding the spectrum of a stretch
  around it (Section 180.3, way (a); `fra_time_from_impulse`). A run other than the one it keeps, or none, is refused
  with "The impulse response is no longer available."
- `pz`, for a curve fit's model: `gain`, `delay` (s), `zeros` and `poles` (pairs `[re, im]` in hertz, as the fit's
  table holds them, Section 13.8), `t_start_ms`, `t_end_ms` and `n_points` (2 to 4096; the page asks for 4000): the
  model's response computed exactly in continuous time (`pz_time_response`, `gateway/src/pz_fit.cpp`).

`fra_time` carries `type`, `mode`, `id`, `ok`, and `error` when `ok` is false. For `ifft` and `measured` it carries
`sample_rate` (the samples' rate, `oversample` times the rate transformed at), `n_fft` (the padded transform's length;
0 for a measured window sent as measured), `oversample` (4, or 1 for a measured window too long to pad), `t0_ms` and
`dt_ms` (the first point's time and the points' spacing), `impulse` (in 1/s) and `step` (the impulse's running sum, a
ratio), every $k$-th sample of the window when it holds more than 4096 times `oversample`, and `steady_state` (the
response at 0 Hz for `ifft`, the step's last value sent for `measured`). `ifft` adds `warning` (phase steps of more
than 150° between neighbouring points), `peak_impulse` and `peak_time_ms`, and `step_rise_ms` and
`step_overshoot_pct`, null when undefined. `pz` carries `t_ms`, `impulse`, `step`, `steady_state`, `step_rise_ms`,
`step_overshoot_pct`, `has_delta`, `delta_weight` (the feedthrough's weight when the model has as many zeros as
poles, left out of `impulse`), `delay_s` and, when there is one, `note`.

'''

EDITS = {
    PLAN: [(None, SECTION_180_5)],  # appended at the end
    IFACE: [
        ("the curve fit of a measurement the page sends (Section 13.8) |",
         "the curve fit of a measurement the page sends (Section 13.8); and `time_response`, the Time response panel's "
         "step and impulse responses, with `id` and the fields of its `mode` (Section 13.15) |"),
        ("\n## 14. Requests from the front end to the engine: averaging and the cross-spectrum\n",
         "\n" + SECTION_13_15 + "## 14. Requests from the front end to the engine: averaging and the cross-spectrum\n"),
    ],
    CH9: [
        (r'''exactly, from its poles and zeros ([@sec:fit-tables]). **Span** runs from 1 to 500 ms, 50 by default. Its line gives,
''',
         r'''exactly, from its poles and zeros, at 4000 points across the window ([@sec:fit-tables]). The measured curves come four
times as finely as the measurement's sample rate: the gateway pads the spectrum with zeros to four times its length
before the inverse transform, and the newest impulse's in the same way, which shows the response between the samples
without changing it ([@sec:fr-gate-norm]). The **Impulse response** panel above still shows the impulse's samples as
measured. **Span** runs from 1 to 500 ms, 50 by default. Its line gives,
'''),
    ],
    CH23: [
        (r'''$\max(1.25 f_\mathrm{hi},\ f_\mathrm{hi} + 4\Delta f)$, with $\Delta f$ the grid's spacing. The rise time from 10 to
90 % and the overshoot follow Åström and Murray's definitions [@astrom_murray, §6.3, p. 6-21]. A curve fit's time
''',
         r'''$\max(1.25 f_\mathrm{hi},\ f_\mathrm{hi} + 4\Delta f)$, with $\Delta f$ the grid's spacing, at most half the rate $f_s$.
The half spectrum, from 0 Hz to $f_s/2$ on the grid $\Delta f = f_s/N$, is then padded with zeros to four times its
length, and the inverse transform of $4N$ points gives samples $1/(4 f_s)$ apart. Every fourth is the sample that the
$N$-point transform gives, and those between are the same band-limited response, its periodic interpolation
[@smith_mdft_interp]: the curve shows the response between the samples without changing it. The bin at $f_s/2$, which
the taper leaves at 0, is halved, since the longer transform would count it twice. The newest impulse measurement's
curve is made four times as fine in the same way, from the spectrum of a stretch of the measured impulse around the
window, with a margin of the window's own length, at least 1024 samples, on either side, so that the stretch's ends,
which the transform joins, stay away from the window. The rise time from 10 to
90 % and the overshoot follow Åström and Murray's definitions [@astrom_murray, §6.3, p. 6-21]. A curve fit's time
'''),
    ],
    CH24: [
        (r'''and Murray's definitions [@astrom_murray, §6.3, p. 6-21, Fig. 6.9].
''',
         r'''and Murray's definitions [@astrom_murray, §6.3, p. 6-21, Fig. 6.9]. The page asks for the response at 4000 points
spread evenly over the window.
'''),
    ],
    BIB: [
        (r'''  note      = {Section "Cross-Correlation"},
  url       = {https://ccrma.stanford.edu/~jos/mdft/Cross_Correlation.html}
}
''',
         r'''  note      = {Section "Cross-Correlation"},
  url       = {https://ccrma.stanford.edu/~jos/mdft/Cross_Correlation.html}
}

@book{smith_mdft_interp,
  author    = {Smith, III, J. O.},
  title     = {Mathematics of the Discrete Fourier Transform ({DFT}), with Audio Applications},
  edition   = {2},
  publisher = {W3K Publishing},
  year      = {2007},
  note      = {Section "Periodic Interpolation (Spectral Zero Padding)"},
  url       = {https://ccrma.stanford.edu/~jos/mdft/Periodic_Interpolation_Spectral_Zero.html}
}
'''),
    ],
    MAP: [
        ("| `sec:fra-page-plots`, the plots | P28.1, P45, P46, P51.6, P144 | I21, I30.5, I30.6 | `fra.js` (the plots, "
         "`drawPolar`), `fra_math.js` (`groupDelay`, `loopMargins`), `nyquist_popup.js`, `gateway/src/fra_calc.cpp` "
         "(`fra_min_phase`, `fra_time_from_response`) |",
         "| `sec:fra-page-plots`, the plots | P28.1, P45, P46, P51.6, P144, P180 (Eq. 579, Table 412) | I13.15, I21, "
         "I30.5, I30.6 | `fra.js` (the plots, `drawPolar`, `timeDataForEntry`), `fra_math.js` (`groupDelay`, "
         "`loopMargins`), `nyquist_popup.js`, `gateway/src/fra_calc.cpp` (`fra_min_phase`, `fra_time_from_response`, "
         "`fra_time_from_impulse`) |"),
        ("findings 1, 2 and 4 | I13, I13.12 | `gateway/src/fra_calc.cpp` (`fra_impulse_gate`, `fra_excitation_band`, "
         "`fra_min_phase`, `fra_time_from_response`, `fra_smooth_fractional_octave`)",
         "findings 1, 2 and 4; P180 (Eq. 579) | I13, I13.12, I13.15 | `gateway/src/fra_calc.cpp` (`fra_impulse_gate`, "
         "`fra_excitation_band`, `fra_min_phase`, `fra_time_from_response`, `fra_time_from_impulse`, "
         "`fra_smooth_fractional_octave`)"),
        ("P117 (Eqs. 472 and 473), P121, P146.6 | I13.8, I13.9 |",
         "P117 (Eqs. 472 and 473), P121, P146.6, P180.4 | I13.8, I13.9, I13.15 |"),
    ],
}
ROW_ANCHOR = "| `time_interp/record_section180.py` |"
ROWS = [
    r"""| `time_interp/edit_time_interp.py` | The code as built (Sections 180.2 to 180.5): `fra_time_from_response` pads the spectrum with zeros to `oversample` (4) times its length and raises its cap as many times; `fra_time_from_impulse` pads a stretch of the newest impulse around the window in the same way; the `time_response` message's mode `measured`; the Time response panel asks for it and for a fit at 4000 points, the Impulse response panel untouched; the panel's bubble; `fra_check.cpp`'s 23 new checks. Each hunk applied to HEAD's text. Arguments: the repository's root, `--check` or `--write`. | Historical |""",
    r"""| `time_interp/edit_time_interp_notes.py` | Plan 180.5, interfaces.md Section 13.15 with the `fra` and `fra_time` rows, the manual's Chapters 9, 23 and 24, the bibliography entry `smith_mdft_interp`, the source map's rows and these index rows; with `--commit` and a message file, all of it and the code of `edit_time_interp.py` committed through a temporary index. Arguments: the repository's root, `--check`, `--write` or `--commit` and the message file. | Historical |""",
]


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def with_hunks(text, path):
    """The text with the hunks for the path (the notes' here, the code's from edit_time_interp), or None."""
    if path in edit_time_interp.EDITS:
        return edit_time_interp.with_hunks(text, path)
    if path == INDEX:
        lines = text.split("\n")
        hits = [i for i, line in enumerate(lines) if line.startswith(ROW_ANCHOR)]
        if len(hits) != 1 or any(line.startswith(ROWS[0][:50]) for line in lines):
            return None
        lines[hits[0] + 1:hits[0] + 1] = ROWS
        return "\n".join(lines)
    if path == IFACE:
        anchor = "| `fra_gate` | to the page that sent a `fra` `gate` |"
        lines = text.split("\n")
        hits = [i for i, line in enumerate(lines) if line.startswith(anchor)]
        if len(hits) != 1 or "| `fra_time` |" in text:
            return None
        lines.insert(hits[0] + 1, "| `fra_time` | to the page that sent a `fra` `time_response` | the Time response "
                                  "panel's curve in the request's mode: the samples' times, `impulse` and `step` "
                                  "(Section 13.15) |")
        text = "\n".join(lines)
    for old, new in EDITS[path]:
        if old is None:  # appended at the end
            if "\n### 180.5 " in text:
                return None
            text = text.rstrip("\n") + "\n" + new
            continue
        if text.count(old) != 1:
            print(f"   {path}: anchor found {text.count(old)} times: {old[:80]!r}")
            return None
        text = text.replace(old, new)
    return text


def check_lines(path, old, new):
    """New prose lines over 120 characters (tables, headings and the bibliography exempt)."""
    if path.endswith((".py", ".cpp", ".h", ".js", ".html", ".bib")):
        return []
    before = set(old.split("\n"))
    return [line for line in new.split("\n") if line not in before and len(line) > 120 and
            not line.startswith(("|", "#"))]


def expected(root):
    out, old = {}, {}
    for path in list(EDITS) + [INDEX] + list(edit_time_interp.EDITS):
        old[path] = git(root, "show", "HEAD:" + path).decode("utf-8")
        new = with_hunks(old[path], path)
        if new is None:
            raise SystemExit(f"{path}: HEAD's text has an anchor not there once, or holds the hunks already")
        long = check_lines(path, old[path], new)
        if long:
            raise SystemExit(f"{path}: new lines over 120 characters: {long}")
        out[path] = new
    return out, old


def write_working(root, path, new, old):
    target = root / path
    raw = target.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text == new:
        return "holds the result already"
    result = new if text == old else with_hunks(text, path)
    if result is None:
        return "LEFT ALONE: it holds other changes and an anchor is not there once"
    target.write_bytes((result.replace("\n", "\r\n") if crlf else result).encode("utf-8"))
    return "written" if text == old else "written, keeping the other changes it held"


def commit(root, message_file):
    message = Path(message_file).read_bytes()
    if (root / ".git" / "index.lock").exists():
        raise SystemExit("the index is locked by another git command; nothing committed")
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    new_texts, old_texts = expected(root)
    contents = {path: text.encode("utf-8") for path, text in new_texts.items()}
    for path in SCRIPTS:
        contents[path] = (root / path).read_bytes().replace(b"\r\n", b"\n")
    blobs = {path: git(root, "hash-object", "-w", "--stdin", data=data).decode().strip()
             for path, data in contents.items()}
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git(root, "read-tree", head, env=env)
        for path, blob in blobs.items():
            git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = git(root, "write-tree", env=env).decode().strip()
    new = git(root, "commit-tree", tree, "-p", head, "-F", "-", data=message).decode().strip()
    git(root, "update-ref", "refs/heads/main", new, head)
    for path, blob in blobs.items():
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
    for path, data in contents.items():
        same = git(root, "show", f"{new}:{path}") == data
        print(f"{path}: {'committed as written' if same else 'DIFFERS in the commit'}")
    for path in new_texts:
        print(f"{path} (working file): {write_working(root, path, new_texts[path], old_texts[path])}")
    print(f"main {head[:8]} -> {new[:8]}")


def main():
    root = Path(sys.argv[1]).resolve()
    if "--commit" in sys.argv[2:]:
        commit(root, sys.argv[sys.argv.index("--commit") + 1])
        return
    new_texts, old_texts = expected(root)
    for path, text in new_texts.items():
        if "--write" in sys.argv[2:]:
            print(f"{path}: {write_working(root, path, text, old_texts[path])}")
        else:
            print(f"{path}: HEAD's text with the hunks, {text.count(chr(10)) - old_texts[path].count(chr(10))} lines"
                  " added")


if __name__ == "__main__":
    main()

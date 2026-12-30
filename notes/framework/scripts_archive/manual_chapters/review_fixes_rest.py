"""Applies the review of the REST sections of the manual's Chapters 5, 8 and 9 against the code (three independent
reads, one a chapter): each passage between a unique start and a unique end is replaced by its corrected text. Line
endings are kept. Run in notes/manual:

    python review_fixes_rest.py [chapter files, all three by default]"""


def between(text, start, end, new):
    """The text with the passage from `start` (unique) through the first `end` after it replaced by `new`."""
    assert text.count(start) == 1, ("start", start[:70])
    i = text.index(start)
    j = text.find(end, i)
    assert j >= 0, ("end", end[:70])
    return text[:i] + new + text[j + len(end):]


CH05 = [
    # the header's note: not for views and display
    ("an open page follows it as it follows another page, and shows", "header for 5 s.",
     "an open page follows it as it follows another page, and after any message but `views` and `display` shows\n"
     "\"A program at ADDRESS sent TYPE\" in its header for 5 s."),
    # Typing numbers: the number taken as one typed in full
    ("1.5 followed by **k** shows 1500 at once, and 100 followed by **m** shows 0.1; Enter",
     "for one typed in full.",
     "1.5 followed by **k** shows 1500 at once, and 100 followed by **m** shows 0.1; Enter\n"
     "or leaving the field then takes the number as one typed in full."),
    # a field left out; the run message
    ("A field left out keeps its value, as on the pages.", "A field left out keeps its value, as on the pages.",
     "A field left out keeps its value, as on the pages, except the `run` message's `running`, which is `true` when left\n"
     "out."),
    # the answer's fields
    ("The answer is a JSON object:\n\n- `replies`:", "- `replies`:",
     "The answer is a JSON object with the message's `type`, the program's page's number `page`, and:\n\n- `replies`:"),
    ("- `done` and `waited_s`: whether a run the program started is still going, and how long the request waited for it.",
     "how long the request waited for it.",
     "- `done` and `waited_s`: `false` while a run that the program started was still going when the wait ended, `true`\n"
     "  otherwise, and how long the request waited."),
    # views: no claim of no work; the other pages' views
    ("**Views.** The program's page shows no view at first, so that the gateway does no work for a program that asks for",
     "goes on with them, so that a program asks for none when it is done:",
     "**Views.** The program's page, made at the program's first request, shows no view at first. A `views` message names\n"
     "the results it wants sent: `scope`, `spectrum`, `spectrogram` and `readout` for the main page's plots and figures,\n"
     "`persist` for the scope's persistence, and the other pages' own, such as `lockin`, `fra`, `meters` and `impedance`. A\n"
     "name left out of the message is off, except `scope`, `spectrum`, `spectrogram` and `readout`, which are on unless the\n"
     "message says `false`, as they are on a page by default; a program therefore names those four every time. From the\n"
     "program's first request on, the gateway reads the scope's and the spectrum's results as it does for an open page,\n"
     "and it computes the readout and the spectrogram while a view asks for them. The views last until the program changes\n"
     "them, also after it has ended, and the work they start in the gateway and the engine goes on with them, so that a\n"
     "program asks for none when it is done:"),
    # 204 and 404
    ("when none comes, the answer is `204` with no body. A name under which nothing has come is",
     "with the view to ask for when that view is off.",
     "when none comes, the answer is `204` with no body if `N` is 1 or more, and `404` if `N` is 0 and nothing has come\n"
     "under the name, with the view to ask for when that view is off."),
    # the min-max comment of the decoding listing
    ("x = x0 + dx * np.arange(points)  # for minimum-maximum pairs: values[:, 0::2] and values[:, 1::2] at x",
     "x = x0 + dx * np.arange(points)  # for minimum-maximum pairs: values[:, 0::2] and values[:, 1::2] at x",
     "x = x0 + dx * np.arange(points // 2 if flags & 1 else points)  # pairs: values[:, 0::2] and values[:, 1::2]"),
    # the persistence's frames
    ("and the persistence's\nframes a picture of a byte per pixel;", "frames a picture of a byte per pixel;",
     "and the persistence's\nframes a picture of a byte a pixel after a header of its own, coded and compressed as its flags say;"),
    # a fresh result
    ("follows `readout` with\n`after=` and `wait=` until its `segments` reaches its `target` (or 1 for an average without end), and then fetches\n"
     "`spectrum`. The readout's `complete` says the same;",
     "The readout's `complete` says the same;",
     "follows `readout` with\n`after=` and `wait=` until its `segments` reaches its `target`, or 1 where `target` is 0 (the latest frame alone, a\n"
     "peak hold, an average without end), and then fetches `spectrum`; for a linear average of a count or of a length in\n"
     "seconds the readout's `complete` turns `true` then too."),
    # the program's description
    ("The program below plays tone 1, restarts the spectrum's average, waits until the average holds only frames measured",
     "draws the scope and the spectrum.",
     "The program below plays tone 1, waits half a second for the tone to come through a wired interface to the input,\n"
     "restarts a linear average of 16 FFT frames, so that the average holds only frames measured with the tone, waits until\n"
     "it is complete, and reads the spectrum and the THD+N; it needs Python 3.9 or later and NumPy, its HTTP requests the\n"
     "standard library alone. The functions `post` and `trace` serve the programs of the other chapters as well.\n"
     "`frontend/examples/rest_example.py` takes the same steps with its checks, prints the strongest line and draws the\n"
     "scope and the spectrum."),
    # the listing
    ("```python\nimport json\nimport struct\nimport urllib.request\n", "    post({\"type\": \"views\", \"scope\": False, \"spectrum\": False, \"spectrogram\": False, \"readout\": False})\n```",
     '''```python
import json
import struct
import time
import urllib.error
import urllib.request

import numpy as np

URL = "http://127.0.0.1:8765"


def post(message, wait=0):
    """Sends one message; returns the answer, with replies, messages and sequences."""
    request = urllib.request.Request(f"{URL}/api/v1/message?wait={wait}", data=json.dumps(message).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=wait + 30) as answer:
        return json.load(answer)


def trace(name, after=0, wait=0):
    """The newest message under a name after sequence number `after`: (sequence, body), or None when none came."""
    try:
        with urllib.request.urlopen(f"{URL}/api/v1/traces/{name}?after={after}&wait={wait}", timeout=wait + 30) as r:
            return None if r.status == 204 else (int(r.headers["Message-Sequence"]), r.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:  # nothing has come under the name yet
            return None
        raise


post({"type": "views", "scope": False, "spectrum": True, "spectrogram": False, "readout": True})
try:
    post({"type": "tone", "on": True, "freq_hz": 997, "dbfs": -20})
    time.sleep(0.5)  # the tone's way from the output to the input
    answer = post({"type": "spectrum", "average": "linear", "length_by": "count", "count": 16, "action": "restart"})
    seq, deadline = answer["sequences"].get("readout", 0), time.monotonic() + 60
    while True:  # until the average of 16 frames measured with the tone is complete
        if time.monotonic() > deadline:
            raise RuntimeError("no complete average within 60 s")
        got = trace("readout", after=seq, wait=5)
        if got is not None:
            seq, readout = got[0], json.loads(got[1])
            if readout.get("complete"):
                break
    _, frame = trace("spectrum")
    kind, channels, points, flags, x0, dx = struct.unpack_from("<IIIIdd", frame, 0)
    level_dbfs = np.frombuffer(frame, dtype="<f4", count=channels * points, offset=32).reshape(channels, points)
    first = readout["measurements"]["spectrum"][0]  # None without a fundamental in the band
    thdn = first and first.get("thdn_db")  # None where the figure has no value
    print(f"peak {level_dbfs[0].max():.1f} dBFS; THD+N", "-" if thdn is None else f"{thdn:.1f} dB")
finally:
    post({"type": "tone", "on": False})
    post({"type": "views", "scope": False, "spectrum": False, "spectrogram": False, "readout": False})
```'''),
    # the CSV routes' queries
    ("(with `?units=density` and `&axis=linear` for the other views)", "(with `?units=density` and `&axis=linear` for the other views)",
     "(with `?units=density`, `?axis=linear` or both for the other views)"),
]

CH08 = [
    # the exact names, per action
    ("The names must be exact: an `input` other", "does nothing and leaves no reply.",
     "The names must be exact, since the gateway takes an unknown one without a refusal: in `set` an `input` other than\n"
     "`single` or `difference` as `single` and a `ref` other than the three as the oscillator, in `fast_set` an unknown\n"
     "`ref` as the generator, and in `ctl_set` an unknown `quantity` as `r` and an unknown `actuator` as `amplitude`; a\n"
     "field of the wrong type keeps its value. An `index` outside its range or an unknown `action` sends nothing to the\n"
     "engine and leaves no reply, while `rate`, `means` and the history's fields in the same message are taken."),
    # the controller's demod
    ("`settings`: `demod`, `quantity` (`r`, `x`, `y`, `phase`)", "`settings`: `demod`, `quantity` (`r`, `x`, `y`, `phase`)",
     "`settings`: `demod` (the fast demodulator, 0 or 1), `quantity` (`r`, `x`, `y`, `phase`)"),
    # Auto phase and the offset's measurement
    ("The replies come in the answer's `replies` under their paths", "deletes the history at once when a program sends `history_clear`.",
     "The replies come in the answer's `replies` under their paths, since the gateway waits for the engine's answer to each\n"
     "command. Two can end later. Auto phase sets the offset at once when the demodulator has enough settled outputs in\n"
     "hand, and the reply says so; otherwise, as right after a Set, the reply says that it waits (\"demodulator 1: Auto\n"
     "phase averaging the newest 10 time constants, S s left\"), and the outcome comes later, in the state alone: the new\n"
     "offset in `lockin.demods.0.phase_deg` with the reply \"phase offset set\", or \"Auto phase cancelled: …\", in\n"
     "`lockin.messages.demod`, which a program reads with `GET /api/v1/state?field=…`. The offset's measurement answers\n"
     "\"measuring: a noise burst plays\" under `delta.message` and ends when `delta.measuring` turns `false`, its result in\n"
     "`delta.frames` and `delta.message`. `wait=` waits for neither. Clear CSV, which the page asks to confirm, deletes the\n"
     "history at once when a program sends `history_clear`."),
    # settled
    ("A demodulator's output is settled, `settled` true, once the\nsettling time after its Set has passed.",
     "settling time after its Set has passed.",
     "A demodulator's output is settled, `settled` true, once the\n"
     "settling time has passed after its Set, a Restart, a retune or a change of the means."),
    # the frames' X and Y
    ("| $2j$, $2j + 1$ for $j = 0$ to 7 | X and Y of demodulator $j + 1$, in FS rms, NaN while it is off |",
     "| $2j$, $2j + 1$ for $j = 0$ to 7 | X and Y of demodulator $j + 1$, in FS rms, NaN while it is off |",
     "| $2j$, $2j + 1$ for $j = 0$ to 7 | X and Y of demodulator $j + 1$, in FS rms or as the ratio with Ratio to; NaN while "
     "it is off and for its first outputs after a change of the output rate |"),
    # the listing: the tone on, a refusal, a deadline
    ("```python\nimport json\nimport math\n\n# post() and trace() as in the program of the main page's chapter\npost({\"type\": \"views\", \"lockin\": True,",
     "          \"readout\": False})\n```",
     '''```python
import json
import math
import time

# post() and trace() as in the program of the main page's chapter
post({"type": "views", "lockin": True, "scope": False, "spectrum": False, "spectrogram": False, "readout": False})
try:
    post({"type": "tone", "on": True, "freq_hz": 1000, "dbfs": -20})  # the reference: tone 1
    answer = post({"type": "lockin", "action": "set", "index": 0, "rate": 100, "means": 2,
                   "settings": {"input": "single", "a": 0, "ref": "generator", "ref_index": 0,
                                "harmonic": 1, "phase_deg": 0, "poles": 4, "tau": 0.1}})
    said = answer["replies"].get("lockin.messages.demod", "")
    if "refused" in said:
        raise RuntimeError(said)
    seq, deadline = answer["sequences"].get("lockin", 0), time.monotonic() + 30
    while True:  # until demodulator 1 has settled after its Set
        if time.monotonic() > deadline:
            raise RuntimeError("demodulator 1 did not settle within 30 s")
        got = trace("lockin", after=seq, wait=2)
        if got is not None:
            seq, demod = got[0], json.loads(got[1])["demods"][0]
            if demod["enabled"] and demod["settled"]:
                break
    print(f"R = {demod['r']:.6g} FS rms, θ = {math.degrees(demod['phase']):.2f}° at {demod['ref_hz']:.3f} Hz")
finally:
    post({"type": "tone", "on": False})
    post({"type": "views", "lockin": False, "scope": False, "spectrum": False, "spectrogram": False,
          "readout": False})
```'''),
]

CH09 = [
    # the view rule and its exemptions
    ("A program measures a frequency response with `fra` messages over the REST routes of [@sec:main-page-rest-routes]. The",
     "and for none\nwhen it is done:",
     "A program measures a frequency response with `fra` messages over the REST routes of [@sec:main-page-rest-routes]. The\n"
     "gateway takes the messages that start, stop or gate a run, and those of the decay views and the time responses, only\n"
     "from a page that shows the view `fra`, and `align` and `forget` from one that shows `fra` or `sweep`; it drops them\n"
     "from another page with no reply. The kept form (`settings`), the curve fit (`fit`, `fit_cancel`) and `fra_outputs`\n"
     "come from any page. So a program asks for the view first, and for none when it is done:"),
    # the examples
    ("Two programs come with the package: `frontend/examples/rest_fra_example.py` runs a stepped sine with one request that",
     "([@sec:fra-page-external]).",
     "Two programs come with the package: `frontend/examples/rest_fra_example.py` runs a stepped sine with one request that\n"
     "waits until the run has ended, prints and draws the result and, with `--save`, writes every row to a CSV file, and\n"
     "`frontend/examples/rest_fra_progress_example.py` measures the same way but prints each point as it comes. Without\n"
     "`--outputs` both play on the outputs ticked on this page and refuse to start while none is ticked, since the run would\n"
     "then average the inputs with nothing played ([@sec:fra-page-external]); with `--outputs` they set the ticked outputs\n"
     "as a start's mask does."),
    # a start without dbfs
    ("takes the gateway's fallback, 0 for the band, the level and the times. A start without `dbfs` therefore plays at\n"
     "0 dBFS, the full scale, and a program sends every field the method uses.",
     "and a program sends every field the method uses.",
     "takes the gateway's fallback, 0 for the band, the level and the times. A start without `dbfs` therefore asks for a\n"
     "peak at full scale, 0 dBFS, which the engine plays unless its level limit lies lower (with `level` `rms` a periodic\n"
     "noise is then refused, its peak above the limit); with the automatic level on, the run starts at its `start_dbfs`\n"
     "instead. A program sends every field the method uses."),
    # outputs: when the mask becomes the ticks
    ("a mask given becomes the ticked outputs, on every page | the page's |",
     "a mask given becomes the ticked outputs, on every page | the page's |",
     "a mask given becomes the ticked outputs, on every page, once the gateway has taken the start | the page's |"),
    # the refusals
    ("A start refused before the\nengine says why there: \"Invalid measurement settings.\" for a missing or malformed field,",
     "The\nengine's refusals of [@sec:fra-page-run] follow in the same field.",
     "A start refused before the\n"
     "engine says why there: \"Invalid measurement settings.\" for a whole-number field (`points`, `output`, `response`,\n"
     "`reference`, `outputs`, `repeats`, `hits`) missing or out of range, or a `level` other than `peak` and `rms`;\n"
     "\"Invalid refinement settings.\" and \"Invalid auto level settings.\"; \"A sweep is running on the Sweeps page: cancel it\n"
     "first.\"; and, with no output ticked, \"No output is ticked: use the Stepped sine or External trigger.\" for an impulse\n"
     "stimulus that plays one. A number of the band, the level or the times that is missing or malformed takes its fallback,\n"
     "which the engine then refuses by name where it must, as \"Start: above 0 Hz.\"; the engine's refusals of\n"
     "[@sec:fra-page-run] follow in the same field."),
    # done and total
    ("`ok`, the `message` that the page's message line shows, a `warning` such as another signal on the\noutputs, and for a start taken the run's number `run` and its count of steps `total`.",
     "the run's number `run` and its count of steps `total`.",
     "`ok`, the `message` that the page's message line shows, a `warning` such as another signal on the\n"
     "outputs, and for a start taken the run's number `run` and its count of stages `total`: the steps of a stepped sine,\n"
     "the stages of a sweep, the periods of a periodic stimulus with its lead-in, or the hits of External trigger."),
    # the free run's end
    ("and the run then needs a reference input and ends complete only at a cancel, so that a `wait=` always runs out.",
     "so that a `wait=` always runs out.",
     "and the run then needs a reference input. It ends complete at a stop, a cancel, Stop output or its\n"
     "stream closing, or fails when its input delivers nothing for 3 s; otherwise a `wait=` runs out."),
    # align
    ("`{\"type\": \"fra\", \"action\": \"align\", \"seconds\": 1, \"dbfs\": -24, \"output\": 0, \"outputs\": 1, \"response\": 0}`, which also\n"
     "takes `dbfs` as 0 when left out,",
     "takes `dbfs` as 0 when left out,",
     "`{\"type\": \"fra\", \"action\": \"align\", \"seconds\": 1, \"dbfs\": -24, \"output\": 0, \"outputs\": 1, \"response\": 0}`, which also\n"
     "takes `dbfs` as 0 when left out, sets the ticked outputs to a mask it gives as a start does, and is refused \"Invalid\n"
     "alignment settings.\" with no output ticked and none given;"),
    # done and total in the status
    ("`done` and `total`, the steps measured and to\n  measure (for a free run the segments averaged, and `total` 0);",
     "(for a free run the segments averaged, and `total` 0);",
     "`done` and `total`, the stages done and to\n"
     "  do as in the reply (for a free run the segments averaged, and `total` 0);"),
    # the result's partial and norm fields
    ("sent while the run measures with `partial` `true` and the points so far, and\n  once more when it has ended, possibly just after the status that says `complete`.",
     "possibly just after the status that says `complete`.",
     "sent while the run measures with `partial` `true` and the points so far, and\n"
     "  once more when it has ended: without `partial` when it completed, possibly just after the status that says\n"
     "  `complete`, while a cancelled or failed run's last result keeps `partial`."),
    ("It carries `run`, `level_dbfs`,\n  `settle_ms`, `dwell_ms` and `dwell_max_ms`, `sample_rate`,",
     "`dwell_max_ms`, `sample_rate`,",
     "It carries `run`, `level_dbfs`,\n  `settle_ms`, `dwell_ms` and `dwell_max_ms`, `offset_frames`, `sample_rate`,"),
    ("`normalized` (with\n  `norm_db` and `norm_deg` when true, the gain and phase at 1 kHz that the gain was divided by),",
     "the gain and phase at 1 kHz that the gain was divided by),",
     "`normalized` (with\n"
     "  `norm_db` and `norm_deg` when true, the value at 1 kHz that the gain was divided by, `norm_deg` 0 since the phase\n"
     "  is not divided),"),
    # the gate's reply and the page's gates
    ("The frequency response of an impulse is the gated one, which the\ngateway computes only when a page asks: the page sends a gate after every impulse, and a program sends it itself,",
     "and a program sends it itself,",
     "The frequency response of an impulse is the gated one, which the\n"
     "gateway computes only when a page asks: the page sends a gate when an impulse arrives while it shows the Impulse\n"
     "response method, and a program sends it itself,"),
    ("`rows` of the frequency, the gain (dB) and the phase (°), `snr_db` and the `revision` sent;",
     "`snr_db` and the `revision` sent;",
     "`rows` of the frequency, the gain (dB) and the phase (°), `snr_db` where the impulse has an estimate of its noise,\n"
     "and the `revision` sent;"),
    ("A synchronised sweep's harmonic responses and every impulse's room\nparameters come by themselves as `fra_harmonics` and `fra_room`.",
     "come by themselves as `fra_harmonics` and `fra_room`.",
     "A synchronised sweep's harmonic responses, and the room parameters\n"
     "and speech transmission index of a complete impulse, come by themselves as `fra_harmonics`, `fra_room` and\n"
     "`fra_sti`."),
    # the fit's delay unit
    ("`settings` the curve fit's setup (`mode`, `poles`, `zeros`, `delay_mode`, `delay`,\n`f_lo`, `f_hi`, `stable` and the others of [@tbl:fra-fit-setup]).",
     "the others of [@tbl:fra-fit-setup]).",
     "`settings` the curve fit's setup (`mode`, `poles`, `zeros`, `delay_mode`, `delay`,\n"
     "`f_lo`, `f_hi`, `stable` and the others of [@tbl:fra-fit-setup]), with `delay` in seconds where the dialog's field is\n"
     "in milliseconds."),
    # what stays in the page
    ("The page computes in its own script, from these results, what a program computes itself:",
     "The gateway keeps only the newest stepped result and the\nnewest impulse.",
     "The page computes in its own script, from these results, what a program computes itself: the measurements list and\n"
     "its 1k Norm switch, Ref with the difference and the ratio, the limits, the group delay and the loop margins, the\n"
     "Nyquist and Nichols plots, Smoothing, the Units in V/V and Pa/V, the reading of imported FRD and CSV files, its Save\n"
     "CSV with the physical units, and the scripts for MATLAB and Python. The gateway computes, for a page that shows the\n"
     "view `fra`, the minimum and the excess phase (`min_phase`, which an imported file without phase also asks for), the\n"
     "time responses of a measurement and of a model (`time_response`) and the decay views (`decay`). It keeps the newest\n"
     "result of each kind, the stepped or external result, the impulse with its gated response, harmonics, room parameters\n"
     "and STI, and the delay kept, but no list of measurements."),
    # the closing note
    ("This program sends `\"outputs\": 1`, so that it measures on output 1 whatever the page has ticked, and leaves output 1\n"
     "ticked on the page afterwards; the example programs leave the outputs as the page has them.",
     "the example programs leave the outputs as the page has them.",
     "This program sends `\"outputs\": 1`, so that it measures on output 1 alone whatever the page has ticked, and leaves\n"
     "output 1 alone ticked on every page afterwards; the example programs leave the ticks as they are unless `--outputs`\n"
     "is given."),
]


def apply(name, edits):
    with open(name, encoding="utf-8", newline="") as f:
        text = f.read()
    nl = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")
    for start, end, new in edits:
        text = between(text, start, end, new)
    with open(name, "w", encoding="utf-8", newline="") as f:
        f.write(text.replace("\n", nl))
    print(name, len(edits), "passages")


if __name__ == "__main__":
    import sys
    chapters = {"ch05_main_page.md": CH05, "ch08_lockin_page.md": CH08, "ch09_fra_page.md": CH09}
    for name in sys.argv[1:] or list(chapters):
        apply(name, chapters[name])

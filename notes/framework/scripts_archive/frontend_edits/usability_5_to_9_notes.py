"""Notes for usability review Sections 5 to 9: the review says what was done for each item, and interfaces.md follows
the pages (Section 8 message rows, 8.2's folder listing, 8.3 what every page shares, 16.6 the page's units, 17.6 the
Input panel's line).

Every replacement must match exactly once. Run once: python usability_5_to_9_notes.py <path to notes/framework>
"""
import sys
from pathlib import Path

REVIEW = [
    ("## 5. Destructive or surprising actions without a warning\n\n",
     "## 5. Destructive or surprising actions without a warning\n\n"
     "All five items are fixed; the rule is in `interfaces.md` Section 8.3. What was done for each item:\n\n"
     "- **5.1:** Reset Leq and holds, Default panels and the trend's Clear ask first and name what is lost (Clear only "
     "while the trend holds values).\n"
     "- **5.2:** Discard asks first, as Delete does.\n"
     "- **5.3:** a new input device or mode asks first while the spectrum's average holds more than one FFT frame or "
     "the spectrogram has rows, naming which; the gateway reports \"reopening the input\" until the engine answers.\n"
     "- **5.4:** the gate last applied is kept across runs, its edges taken relative to the impulse's peak.\n"
     "- **5.5:** a WAV that does not exist yet is linked as \"Export as WAV\", with a tooltip saying that it is written "
     "into the data folder first; after a click the page shows the per cent written (from the file's growing length "
     "in the folder listing) and the seconds so far, until the listing shows the WAV complete.\n\n"
     "The findings as they were made:\n\n"),
    ("## 6. Naming, units and consistency\n\n",
     "## 6. Naming, units and consistency\n\n"
     "All eight items are fixed. What was done for each item:\n\n"
     "- **6.1:** the controller shows every phase in degrees, for the held quantity and the actuator, and converts to "
     "the engine's radians when it sends (`interfaces.md` 16.6). The gains carry their units, for example \"FS peak "
     "per FS rms per s\", and so do the limits and the slew limit; the labels follow the quantity and the actuator.\n"
     "- **6.2:** the engine's tone 0 is \"the tone generator\" on every page and \"tone 1\" where a number is asked "
     "for (tones 2 to 4 are left for other programs).\n"
     "- **6.3:** the level's label follows the kind: \"Peak level (dBFS)\", \"Peak level of each tone (dBFS)\" for "
     "the multitone, and \"RMS level (dBFS, a full-scale sine is 0)\" for the noises.\n"
     "- **6.4:** the FRA legend says \"H1 estimator\" and \"H2 estimator\" with their definitions as tooltips; the "
     "distortion plot names its traces THD, 2nd, 3rd and 4th harmonic, each in its trace's colour.\n"
     "- **6.5:** the box says \"Lock to a spectrum bin\" on the main page and \"Lock to a bin of the main page's "
     "spectrum\" on the generator page, with a tooltip.\n"
     "- **6.6:** the main page's buttons say what they act on (Hold plots, Stop scope, Single trace, Restart "
     "averaging, Stop averaging, Start tone, Start source 1); the FRA page says Save CSV and Save WAV, and its "
     "disconnection text is the one of the other pages.\n"
     "- **6.7:** a demodulator keeps one colour wherever it is drawn, from its number; with X and Y shown, Y is "
     "dashed. The number in both tables is written in that colour as the key.\n"
     "- **6.8:** the main page's Hold label follows the gateway's state at every message, and every held plot says "
     "\"held\" in the caution colour; on the Lock-in page Hold also freezes the statistics.\n\n"
     "The findings as they were made:\n\n"),
    ("## 7. Values cannot be copied\n\n",
     "## 7. Values cannot be copied\n\n"
     "Fixed. The readouts of the main, generator, Lock-in and Meters pages go through `showIn` (`plot.js`, the same "
     "code in `lockin.js`): a readout with text selected in it is left alone until the selection goes, and otherwise "
     "only the text and attributes that changed are written, so that the elements stay. A meter panel moves only by "
     "its head. The finding as it was made:\n\n"),
    ("## 8. Settings forgotten on reload\n\n",
     "## 8. Settings forgotten on reload\n\n"
     "Fixed. The view-only controls listed below carry `data-persist`, and Close on a plot goes through its Show box's "
     "change event, so that the shared header stores it (`interfaces.md` 8.3, item 5). The finding as it was made:\n\n"),
    ("## 9. Polish\n\nThese are small but numerous:\n\n",
     "## 9. Polish\n\n"
     "All items are fixed except the trigger level's decimals, which are the owner's decision. What was done:\n\n"
     "- **Tooltips** on every control listed below.\n"
     "- **ASCII numbers:** \"-\" in the option labels, \"about\" for the gate's resolution, \"length not recorded\" "
     "for a recording without a frame count; `toLocaleString` was already gone.\n"
     "- **Fixed-width boxes** for \"Input packets\" and \"measured ... Hz\".\n"
     "- **Small faults:** θ lines break at the ±180° wrap; the plot is headed \"X-Y plot\" with \"Y up, X across\"; "
     "each cross-spectrum list offers every channel but the other one's, and the gateway does not take one channel "
     "twice; the Measurements table has a row per reported harmonic, up to the Harmonics setting; the generator "
     "trigger offers tones 1 to 4; Escape anywhere on the generator page shuts the open dialog; the meters' buttons "
     "use the Segoe caption glyphs.\n"
     "- **`interfaces.md`** has the `spectrum` row's `overlap`, `triggered` and `blackmanharris7`, the Meters page in "
     "Section 8.3, and the Input panel now has the rate line that Section 17.6 describes.\n\n"
     "The findings as they were made:\n\n"),
]

IFACE = [
    # the spectrum row: the fields the pages send
    ("| `spectrum` | `nfft` (a power of two from 256 to 262144), `window` (`rect`, `hann`, `blackmanharris` or "
     "`flattop`), ",
     "| `spectrum` | `nfft` (a power of two from 256 to 262144), `window` (`rect`, `hann`, `blackmanharris`, "
     "`blackmanharris7` (7 terms) or `flattop`), `overlap` (0, 0.5, 0.75 or 0.875 of a segment), `triggered` (true: "
     "each FFT frame starts at the scope's trigger, one frame per trigger), "),
    ("`pair` ([a, b], two different input channels from 0)",
     "`pair` ([a, b], two different input channels from 0; a pair of one channel twice is not taken)"),
    ("`input_message` (the engine's reply to the page's last `input` request)",
     "`input_message` (the engine's reply to the page's last `input` request; \"reopening the input\" while a reopening "
     "waits for the engine)"),
    ("`streams` with `stream`, `sidecar`, `phase`, `sample_rate`, `channels`, `frames`, `seconds`, `frames_missed`, "
     "`ended`, `device`, `started_utc`)",
     "`streams` with `stream`, `sidecar`, `phase`, `sample_rate`, `channels`, `frames`, `seconds`, `frames_missed`, "
     "`ended`, `device`, `started_utc`, `wav`, true when the WAV export exists, is newer than the sidecar and is at "
     "least the samples' length plus its 58-byte header, and `wav_done`, the WAV's length over the samples' while it "
     "is written, or null)"),
    ("Every page (`index.html`, `generator.html`, `lockin.html`, `fra.html`, `files.html`) has the same header",
     "Every page (`index.html`, `generator.html`, `lockin.html`, `fra.html`, `meters.html`, `files.html`) has the same "
     "header"),
    ("event, so the page acts on it). Controls the gateway sets at a page's first state message are not marked.\n",
     "event, so the page acts on it). Controls the gateway sets at a page's first state message are not marked. The "
     "view-only controls are marked: on the main page the frequency axis, the vertical range, the bottom of the scale, "
     "the octave bands and their resolution, and the spectrogram's orientation, history, colour map and the top and "
     "bottom of its colour scale; on the generator page the preview's vertical range, frequency axis and spectrum "
     "bottom; on the Lock-in page the strip chart's quantity, the X-Y persistence and the fading; on the FRA page "
     "the smoothing and the phase wrap. A plot closed with its Close button goes through its Show box's change event, "
     "so that it is remembered as one closed with the box.\n"),
    ("No page shows old data as if it were live (usability review, Section 3).",
     "A page asks before it throws something away (usability review, Section 5), and names what is lost: on the "
     "Meters page Reset Leq and holds, Default panels and the trend's Clear; on the Files page Discard and Delete; on "
     "the main page a new input device or mode while the spectrum's average or the spectrogram holds something, and a "
     "new output while a tone or a source plays; closing the spectrogram while it has rows. The FRA page keeps the "
     "gate last applied for the next run, relative to the impulse's peak.\n\n"
     "One name for one thing (usability review, Section 6): the engine's tone 0 is \"the tone generator\" and \"tone "
     "1\" where a number is asked for; a button names what it acts on where a page has several of a kind (Hold plots, "
     "Stop scope, Stop averaging, Start tone, Start source n); Save CSV and Save WAV download; a demodulator has one "
     "colour, from its number, in every plot, with its number in that colour in the tables as the key. A held plot "
     "says \"held\" at its top right in the caution colour; the Lock-in page's Hold freezes its strip chart, X-Y plot "
     "and statistics. A level's label says whether it is a peak or an rms level referred to a full-scale sine.\n\n"
     "Values can be selected and copied (usability review, Section 7): the readouts go through `showIn` (`plot.js`, "
     "the same in `lockin.js`), which leaves a readout with a selection in it alone until the selection goes and "
     "otherwise writes only the text and attributes that changed. A meter panel moves by its head only. Escape "
     "anywhere on the generator page shuts its open dialog.\n\n"
     "No page shows old data as if it were live (usability review, Section 3)."),
    ("2. **Reopening on another endpoint.** Code 60 takes an endpoint identifier",
     "2. **Reopening on another endpoint.** Code 60 takes an endpoint identifier"),
]

IFACE_166 = [
    ("`limited`, `no_tone`, `measured`, `error`, `output`, the settings and `index`); the page's actions are in Section 8.\n",
     "`limited`, `no_tone`, `measured`, `error`, `output`, the settings and `index`); the page's actions are in Section 8.\n"
     "The Lock-in page shows every phase in degrees, for $\\theta$ as the held quantity and for the tone's phase as the "
     "actuator, and converts when it sends and when it shows: the setpoint goes to the gateway in degrees (the gateway "
     "converts it), the limits and the slew limit are multiplied by $\\pi/180$ for a phase actuator, and a gain by "
     "$s_a/s_q$, where $s_a$ and $s_q$ are $\\pi/180$ for a phase actuator or quantity and 1 otherwise, since a gain is "
     "the actuator's change per unit of error. Each field's label carries its unit, for example \"Integral gain (FS "
     "peak per FS rms per s)\".\n"),
]


def apply(path, pairs):
    raw = path.read_bytes().decode("utf-8")  # as stored: read_text would turn CRLF into LF unseen
    nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if old == new:
            continue
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: {n} matches for {old[:80]!r}")
        s = s.replace(old, new)
    path.write_bytes(s.replace("\n", nl).encode("utf-8"))
    print(f"{path.name}: done")


if __name__ == "__main__":
    notes = Path(sys.argv[1])
    apply(notes / "usability_review.md", REVIEW)
    apply(notes / "interfaces.md", IFACE + IFACE_166)

r"""The correlation page as built, its pages' part (framework_plan.md, Section 145): interfaces.md's Section 41.9 (the
page at /correlation, its controls, the settings kept by the rule of the kept forms, the entries, the region's peak;
the Settings dialog's active channels and the browser's copy of the table; the main page's ticks among the active
channels and its Cross-spectrum box without the correlation), Section 41.8's checks with the pages' own, and
frontend/README.md's zoom check without the main page's correlation. Anchored edits; a file already edited is left as
it is; the files keep their line endings.

Usage: python notes_correlation_page_section.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402

IF = "notes/framework/interfaces.md"
RM = "frontend/README.md"
E = []
P = []  # (file, old, new): within the one paragraph whose lines, joined, hold old; the paragraph wrapped again


def edit(path, old, new):
    E.append((path, old, new))


def para(path, old, new):
    P.append((path, old, new))


def W(t):
    return wrap_md(t)


S419 = [
    "### 41.9 The page",
    W("**Where.** `correlation.html` and `correlation.js`, served at `/correlation`, the eleventh entry of every page's "
      "list of links, after Calibration (framework_plan.md, Section 145.8). The page asks for the view `correlation` and "
      "no other, and reads the state and the messages of kind 12."),
    W("**The plot.** Each row received is drawn in its colour against the lag (seconds), a positive lag meaning the "
      "entry's second signal later; the plain forms on a scale of $\\pm 1$, a phase transform's on one that follows its "
      "largest magnitude. The lags beyond the search limit ($0.7$ of the lags the record gives) are shaded; each row's "
      "automatic peak is marked by a small circle; the cursor reads the lag in ms and in frames in slots of fixed width. "
      "Zoom, Undo and Home as on every plot (Section 9.8). Peak in region arms a drag on the plot, as Zoom arms a zoom "
      "(arming one disarms the other; Escape disarms it); the region, dragged or typed in ms (kept in the browser), gives "
      "each row's peak within it by the gateway's rule (`meas_correlation_peak_range`: a pair's value of largest "
      "magnitude, an autocorrelation's largest value where the region lies at positive lags), refined by the same "
      "parabola. The table under the plot gives each row's automatic peak and its region's peak, lag in ms and frames, "
      "and height."),
    W("**The side panels.** Status: the averager's state, the entries running and those ticked that wait for active "
      "channels, the records averaged and what they are worth, the offset that paired the outputs, the gateway's reply. "
      "Entries: an autocorrelation for each active input, a cross-correlation for each pair of them, and one for each "
      "active output with each active input, each with its tick and, for a pair, Inv. and PHAT; built again when the "
      "active lists change, an entry whose channel goes inactive leaving the list while its tick stays. Record: the "
      "record length (1024 to 524 288 points), the estimator, the overlap, the offset of an output's pair, and a line of "
      "the lags reached. Averaging: the spectrum's modes but peak hold and the vector average, the count of records or "
      "the duration, Skip clipped records, Restart averaging and Stop averaging (Continue averaging while held)."),
    W("**The settings.** The page follows `state.correlation_settings` by the rule of the kept forms (`follow.js`, "
      "Section 8.3), sending the fields that changed (`{type: \"correlation\", action: \"settings\", settings}`), and keeps "
      "a copy in the browser (`scm-ui:/correlation:settings`); while the gateway holds none, after it started, the page "
      "sends its browser's copy over the defaults (framework_plan.md, Section 145.15: 8192 points, circular, 50 %, the "
      "latest record, nothing ticked)."),
    W("**The active channels elsewhere.** The Settings dialog shows, under each direction's device, a box for each "
      "channel of the stream open, ticked as the gateway's list for that device holds it; a change sends "
      "`{type: \"active_channels\", direction, device, channels}`, one input staying active. Every page's `settings.js` "
      "keeps the gateway's table in the browser (`scm-active-channels`) and sends it, once a connection, while the "
      "gateway holds none. The main page's scope and spectrum ticks offer the active inputs alone (`channelTicks`' "
      "`build(n, active)`), the default's first two counted among them, an inactive channel's tick kept so that it "
      "comes back as it was; its Cross-spectrum box offers off, the real part, the real part with its sign and the "
      "magnitude, without a lag plot or a delay line (Section 30.1)."),
]

edit(IF, "## 42. Modulation on the generator's rows\n", "\n\n".join(S419) + "\n\n## 42. Modulation on the generator's rows\n")
para(IF, "`main_check.cpp` (the peak rule over a range of lags); `files_check.cpp` and `preset_check.cpp` (no correlation "
         "from the spectrum; the active lists saved).",
     "`main_check.cpp` (the peak rule over a range of lags); `files_check.cpp` and `preset_check.cpp` (no correlation "
     "from the spectrum; the active lists saved); `frontend/checks/correlation_page_check.js` (the page: views, settings "
     "sent and followed, entries, kind 12, the region's peak, status, buttons) and `correlation_render_check.py` (the "
     "page in a headless Edge with made-up rows); `page_logic_check.js`, `settings_check.js` and `zoom_render_check.py` "
     "without the main page's correlation; the checks of the pages' links counting eleven.")
edit(RM, "scope, spectrum, correlation and slices, the Meters trend", "scope, spectrum and slices, the Meters trend")


def apply(root):
    root = Path(root)
    cache = {}
    done = already = 0
    for path, old, new in E:
        if path not in cache:
            raw = (root / path).read_bytes().decode("utf-8")
            cache[path] = [raw.replace("\r\n", "\n"), "\r\n" in raw]
        text = cache[path][0]
        # the old text wrapped in the file: compare with the lines joined
        flat = " ".join(text.split("\n")) if old not in text and "\n" not in old else None
        if text.count(new) == 1:
            already += 1
        elif text.count(old) == 1:
            cache[path][0] = text.replace(old, new)
            done += 1
        elif flat is not None:
            raise SystemExit(f"{path}: the anchor is not there as one line: {old[:70]!r}")
        else:
            raise SystemExit(f"{path}: the anchor is there {text.count(old)} times: {old[:70]!r}")
    for path, old, new in P:
        if path not in cache:
            raw = (root / path).read_bytes().decode("utf-8")
            cache[path] = [raw.replace("\r\n", "\n"), "\r\n" in raw]
        paras = cache[path][0].split("\n\n")
        joined = [" ".join(x.split("\n")) for x in paras]
        if sum(new in j for j in joined) == 1:
            already += 1
            continue
        hits = [i for i, j in enumerate(joined) if old in j]
        if len(hits) != 1:
            raise SystemExit(f"{path}: the paragraph's text is in {len(hits)} paragraphs: {old[:70]!r}")
        paras[hits[0]] = W(joined[hits[0]].replace(old, new))
        cache[path][0] = "\n\n".join(paras)
        done += 1
    for path, (text, crlf) in cache.items():
        (root / path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"{done} edits made, {already} found made already")


if __name__ == "__main__":
    apply(sys.argv[1])

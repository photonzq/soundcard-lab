"""Status lines that only repeat their folded box's summary are hidden, at the user's request ("Remove them"); a line
that says more than its summary stays. The main page: the scope's run state and the averaging progress always feed
their summaries word for word, so they stay as the summaries' source but are hidden; the tone's line is hidden while
the summary copies it (it shows again when the gateway is lost); the sources' line is hidden only for "No source
plays." (the summary says "none playing"), not when it lists what plays or carries a message. The Lock-in page: the
offset's state line is hidden while it says "not set", which the summary already says. Every anchor is checked before
any file is written. Run from the repository root: python hide_repeated_states.py ."""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) / "frontend" / "web"
EDITS = {
    "index.html": [
        ('<p id="scope-state" class="small value"></p>', '<p id="scope-state" class="small value" hidden></p>'),
        ('<p id="avg-state" class="small value"></p>', '<p id="avg-state" class="small value" hidden></p>'),
    ],
    "app.js": [
        ('''            $("tone-state").textContent = "unknown: the gateway is not reachable";
            $("src-state").textContent = "unknown: the gateway is not reachable";''',
         '''            $("tone-state").textContent = "unknown: the gateway is not reachable";
            $("src-state").textContent = "unknown: the gateway is not reachable";
            $("tone-state").hidden = $("src-state").hidden = false;  // these say more than the summaries now'''),
        ('''        $("src-state").textContent = "Tick at least one output.";
        return;''',
         '''        $("src-state").textContent = "Tick at least one output.";
        $("src-state").hidden = false;
        return;'''),
        ('''    $("sum-tone").textContent = $("tone-state").textContent;''',
         '''    $("sum-tone").textContent = $("tone-state").textContent;
    // A status line that only repeats its box's summary is hidden (the scope's run state and the averaging progress
    // are hidden in the page itself and feed their summaries); one that says more stays.
    $("tone-state").hidden = true;'''),
        ('''    $("src-state").textContent = ss;''',
         '''    $("src-state").textContent = ss;
    $("src-state").hidden = ss === "No source plays.";  // the summary says "none playing"'''),
    ],
    "lockin.js": [
        ('''    if (delta.source === "measured" && delta.ratio != null)
        stat.append(`; peak ${g(delta.ratio, 3)} times the next, quality ${g(delta.quality, 3)}`);''',
         '''    if (delta.source === "measured" && delta.ratio != null)
        stat.append(`; peak ${g(delta.ratio, 3)} times the next, quality ${g(delta.quality, 3)}`);
    stat.hidden = state === "not set";  // the summary already says "not set"'''),
    ],
}
out = {}
for name, edits in EDITS.items():
    t = (ROOT / name).read_text(encoding="utf-8")
    for old, new in edits:
        if t.count(old) != 1:
            raise SystemExit(f"{name}: anchor found {t.count(old)} times: {old[:70]!r}; nothing written")
        t = t.replace(old, new)
    out[name] = t
for name, t in out.items():
    (ROOT / name).write_text(t, encoding="utf-8", newline="\n")
    print(f"{name}: {len(EDITS[name])} edits")

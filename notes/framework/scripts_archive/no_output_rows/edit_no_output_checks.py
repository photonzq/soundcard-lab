"""framework_plan.md Section 119.4, the checks: a row's mask of 0 is no output, every output the full mask. The page
checks' states that meant every output by 0 say 0xFFFFFFFF; generator_page_check.js checks that unticking a source's
last output sends mask 0 and keeps it on, that a row on no output shows no box ticked, is named "(no output)" on the
line of what plays and keeps its wire live to its modulation box, and that the FRA stimulus still keeps one output (its
refusal then serves the checks of GEN-3); calibration_page_check.js checks the full mask on both rows and mask 0 on
none. The Python checks that started a tone or a source on every output with 0 send 0xFFFFFFFF. Each anchor must occur
as counted; each file keeps its line endings.

Usage: python edit_no_output_checks.py <repository root>"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def edit(rel, pairs, regex=()):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for pattern, new, count in regex:  # first, so that the text the pairs add is left as written
        s, n = re.subn(pattern, new, s)
        if n != count:
            raise SystemExit(f"{rel}: {pattern!r} replaced {n} times, expected {count}")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel} written ({'CRLF' if crlf else 'LF'})")


GEN = "frontend/checks/generator_page_check.js"
edit(GEN, [
    ("// Source 3 (number 2) plays a square on output 2 only; source 5 (number 4) plays pink noise on every output (mask 0).\n",
     "// Source 3 (number 2) plays a square on output 2 only; source 5 (number 4) plays pink noise on every output (the full\n"
     "// mask, 0xFFFFFFFF; a mask of 0 is no output, framework_plan.md Section 119).\n"),
    ("check(\"source 5 with mask 0 shown on both outputs (1 = yes)\",",
     "check(\"source 5 with the full mask shown on both outputs (1 = yes)\","),
    ("check(\"the tone, mask 0, shown on both outputs (1 = yes)\",",
     "check(\"the tone, the full mask, shown on both outputs (1 = yes)\","),
    ("n0 = sent.length;\n"
     "junc(3, 1).checked = false;\n"
     "fire(junc(3, 1), \"change\");\n"
     "check(\"unticking the last output of source 3: refused, box ticked again, no message (1 = yes)\",\n"
     "      sent.length === n0 && junc(3, 1).checked && elements[\"diag-refusals\"].textContent ===\n"
     "      \"Source 3 keeps at least one output; its On box switches it off.\" ? 1 : 0, 1, 0);\n"
     "check(\"the page's refusal on the refusals line, not on the line of what plays (1 = yes)\",\n"
     "      elements[\"diag-refusals\"].title === elements[\"diag-refusals\"].textContent &&\n"
     "      elements[\"diag-playing\"].textContent === \"Playing: Source 3, Source 5.\" ? 1 : 0, 1, 0);\n"
     "// GEN-3: the page's own refusal goes at the next action on the page, a press of the pointer or of a key anywhere.\n"
     "(docListeners.pointerdown || []).forEach(fn => fn({type: \"pointerdown\"}));\n"
     "check(\"a pointer pressed anywhere on the page clears the page's refusal, the line keeps its place (1 = yes)\",\n"
     "      elements[\"diag-refusals\"].textContent === \"\" && !elements[\"diag-refusals\"].hidden ? 1 : 0, 1, 0);\n"
     "junc(3, 1).checked = false;\n"
     "fire(junc(3, 1), \"change\");\n",
     "// A tone or a source may be left with no output and stay on, to modulate another row (framework_plan.md, Section\n"
     "// 119): unticking its last box sends mask 0 without 'on'.\n"
     "n0 = sent.length;\n"
     "junc(3, 1).checked = false;\n"
     "fire(junc(3, 1), \"change\");\n"
     "m = sent[sent.length - 1];\n"
     "check(\"unticking the last output of source 3: source message with channels 0 and no 'on', no refusal (1 = yes)\",\n"
     "      sent.length === n0 + 1 && m.type === \"source\" && m.slot === 2 && m.channels === 0 && !(\"on\" in m) &&\n"
     "      elements[\"diag-refusals\"].textContent === \"\" ? 1 : 0, 1, 0);\n"
     "// the gateway's state with source 3 on no output: no box ticked, its On box ticked, named so on the line of what\n"
     "// plays, its wire live from its block to its modulation box's right edge and on no bus\n"
     "srcs[2] = source(2, {on: true, playing: true, channels: 0, applied_db: -20});\n"
     "deliver(stateMsg(stream(\"output\", 2), srcs));\n"
     "{\n"
     "    const allN = descendants(d), jN = allN.filter(e => e.className?.split(\" \").includes(\"junction\"));\n"
     "    const onN = allN.filter(e => e.tagName === \"INPUT\" && e.type === \"checkbox\" &&\n"
     "                             !e.className?.split(\" \").includes(\"junction\"));\n"
     "    check(\"source 3 on no output: both its boxes unticked, its On box ticked (1 = yes)\",\n"
     "          !jN[3 * 2].checked && !jN[3 * 2 + 1].checked && onN[3].checked ? 1 : 0, 1, 0);\n"
     "    check(`the line of what plays names it ('${elements[\"diag-playing\"].textContent}', 1 = 'Playing: Source 3 (no ` +\n"
     "          \"output), Source 5.')\", elements[\"diag-playing\"].textContent === \"Playing: Source 3 (no output), Source 5.\" ?\n"
     "          1 : 0, 1, 0);\n"
     "    const svgN = allN.find(e => e.tagName === \"SVG\");\n"
     "    const liveN = svgN.children.filter(e => e.tagName === \"LINE\" && e.attrs.class === \"wire live\");\n"
     "    const rowsN = liveN.filter(e => e.attrs.y1 === e.attrs.y2).sort((a, b) => a.attrs.y1 - b.attrs.y1);\n"
     "    check(\"wires in the accent colour: the rows of sources 3 and 5, and two segments on each bus (count)\",\n"
     "          liveN.length, 6, 0);\n"
     "    check(\"source 3's live wire ends before the buses, at its modulation box (1 = yes)\",\n"
     "          rowsN.length === 2 && rowsN[0].attrs.x2 < rowsN[1].attrs.x2 ? 1 : 0, 1, 0);\n"
     "}\n"
     "srcs[2] = source(2, {on: true, playing: true, channels: 2, applied_db: -20});\n"
     "deliver(stateMsg(stream(\"output\", 2), srcs));\n"
     "// The FRA stimulus (row 12) keeps at least one output: the measurement plays it.\n"
     "n0 = sent.length;\n"
     "junc(12, 0).checked = false;\n"
     "fire(junc(12, 0), \"change\");\n"
     "check(\"unticking the FRA stimulus's last output: refused, box ticked again, no message (1 = yes)\",\n"
     "      sent.length === n0 && junc(12, 0).checked && elements[\"diag-refusals\"].textContent ===\n"
     "      \"FRA stimulus keeps at least one output.\" ? 1 : 0, 1, 0);\n"
     "check(\"the page's refusal on the refusals line, not on the line of what plays (1 = yes)\",\n"
     "      elements[\"diag-refusals\"].title === elements[\"diag-refusals\"].textContent &&\n"
     "      elements[\"diag-playing\"].textContent === \"Playing: Source 3, Source 5.\" ? 1 : 0, 1, 0);\n"
     "// GEN-3: the page's own refusal goes at the next action on the page, a press of the pointer or of a key anywhere.\n"
     "(docListeners.pointerdown || []).forEach(fn => fn({type: \"pointerdown\"}));\n"
     "check(\"a pointer pressed anywhere on the page clears the page's refusal, the line keeps its place (1 = yes)\",\n"
     "      elements[\"diag-refusals\"].textContent === \"\" && !elements[\"diag-refusals\"].hidden ? 1 : 0, 1, 0);\n"
     "junc(12, 0).checked = false;\n"
     "fire(junc(12, 0), \"change\");\n"),
    ("// the tone generator and tones 2 to 4 play on both outputs too (mask 0): one warning, the rows named in their order\n",
     "// the tone generator and tones 2 to 4 play on both outputs too (the full mask): one warning, the rows named in their\n"
     "// order\n"),
], regex=[(r"channels: 0(?=[,}])", "channels: 0xFFFFFFFF", 10)])

edit("frontend/checks/calibration_page_check.js", [
    ("    deliver(state(CAL, {tone: {on: true, channels: 0}}));\n"
     "    check(\"CAL-11: tone 1 on every output (channels 0): both rows playing (1 = yes)\",\n"
     "          getById(\"cal-out-tone-0\").textContent === \"playing\" && getById(\"cal-out-tone-1\").textContent === \"playing\" ? 1 : 0, 1, 0);\n",
     "    deliver(state(CAL, {tone: {on: true, channels: 0xFFFFFFFF}}));\n"
     "    check(\"CAL-11: tone 1 on every output (the full mask): both rows playing (1 = yes)\",\n"
     "          getById(\"cal-out-tone-0\").textContent === \"playing\" && getById(\"cal-out-tone-1\").textContent === \"playing\" ? 1 : 0, 1, 0);\n"
     "    deliver(state(CAL, {tone: {on: true, channels: 0}}));\n"
     "    check(\"CAL-11: tone 1 on with no output (channels 0, framework_plan.md Section 119): both rows off (1 = yes)\",\n"
     "          getById(\"cal-out-tone-0\").textContent === \"off\" && getById(\"cal-out-tone-1\").textContent === \"off\" ? 1 : 0, 1, 0);\n"),
    ("    deliver(state(CAL, {tone: {on: true, channels: 0}}));\n"
     "    check(\"CAL-11: tone 1 on every output: both buttons 'Stop tone' (1 = yes)\",\n",
     "    deliver(state(CAL, {tone: {on: true, channels: 0xFFFFFFFF}}));\n"
     "    check(\"CAL-11: tone 1 on every output: both buttons 'Stop tone' (1 = yes)\",\n"),
])

# the Python checks: every output is the full mask
for rel, count in (("frontend/checks/end_to_end_check.py", 2), ("frontend/checks/lockin_end_to_end_check.py", 1),
                   ("frontend/checks/feedback_end_to_end_check.py", 1), ("frontend/checks/histogram_live_check.py", 1),
                   ("frontend/checks/meters_live_check.py", 1), ("frontend/checks/retune_live_check.py", 1),
                   ("frontend/checks/tone_bin_lock_check.py", 2)):
    edit(rel, [], regex=[(r"channels=0(?=[,)])", "channels=0xFFFFFFFF", count)])
edit("frontend/checks/generator_render_check.py", [], regex=[(r"\"channels\": 0(?=[,}])", "\"channels\": 0xFFFFFFFF", 2)])
edit("frontend/checks/lockin_page_render_check.py", [], regex=[(r"\"channels\": 0(?=[,}])", "\"channels\": 0xFFFFFFFF", 1)])
edit("frontend/checks/engine_results_check.py", [
    ("    rig.cmd(L.CMD_TONE_SET, target=0, args=(TONE_HZ, 0.1 * GAIN), iargs=(0,))\n",
     "    rig.cmd(L.CMD_TONE_SET, target=0, args=(TONE_HZ, 0.1 * GAIN), iargs=(L.EVERY_OUTPUT,))\n"),
    ("iargs=(L.SOURCE_KINDS[kind] + 256 * sub, 0, i2, i3),",
     "iargs=(L.SOURCE_KINDS[kind] + 256 * sub, L.EVERY_OUTPUT, i2, i3),"),
])
edit("frontend/checks/passthrough_live_check.py", [
    ("iargs=(L.SOURCE_KINDS[\"pass\"] + 256 * args.ring, 0, 0, 0))",
     "iargs=(L.SOURCE_KINDS[\"pass\"] + 256 * args.ring, L.EVERY_OUTPUT, 0, 0))"),
    ("iargs=(L.SOURCE_KINDS[\"white\"] + 256 * 1, 0, 7, 0))",
     "iargs=(L.SOURCE_KINDS[\"white\"] + 256 * 1, L.EVERY_OUTPUT, 7, 0))"),
])
edit("frontend/scm_client/layout.py", [
    ("CMD_SOURCE_SET, CMD_SOURCE_OFF, CMD_SOURCE_BURST, CMD_SOURCE_STATUS = 40, 41, 42, 43\n",
     "CMD_SOURCE_SET, CMD_SOURCE_OFF, CMD_SOURCE_BURST, CMD_SOURCE_STATUS = 40, 41, 42, 43\n"
     "# The output mask of codes 20 and 40 for every output: bits above the stream's outputs are cut, so the full mask is\n"
     "# every output whatever the device; 0 is no output (interfaces.md, Section 5; framework_plan.md, Section 119).\n"
     "EVERY_OUTPUT = 0xFFFFFFFF\n"),
])

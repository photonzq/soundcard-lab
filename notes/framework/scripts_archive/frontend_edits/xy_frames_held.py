"""The X-Y window's persistence line gives the frames the picture holds (plan Section 76.9, the user's choice): with a
length in seconds the frames of the last length by frame number, frames lost at a break left out; with an infinite
length every frame since the last clear. Engine: PersistConfig.rate, the spans of frame numbers and persist_xy_held
(persistence.h/.cpp), the live processor's rate and count (live.cpp), PersistResultInfo.frames_held and results layout
version 8 (results_layout.h), layout_dump.cpp; gateway: bit 19 and the count on X-Y pictures (main_page.cpp); pages:
the main page's parsing and relay (app.js), the window's line (xy.js); layout.py; checks in dsp_checks.cpp,
core_checks.cpp, page_logic_check.js and xy_live_check.py; plan Section 76.9 (Eq. 291, Table 172); interfaces.md
Sections 8, 10, 24.4, 24.5 and 33.5; the scripts_archive row. Every passage must match exactly once, and Eq. 291 and
Table 172 must be free, or nothing is written. Run from the repository root."""
import re
import sys
import textwrap
from pathlib import Path

ROOT = Path.cwd()
E = {}  # path -> list of (old, new)

E["engine/src/persistence.h"] = [
    ("// per-sample rule, each run of frames joined to the run before when it follows on without a break. It needs no\n"
     "// trigger and no trace; its length is in seconds of capture (or infinite).\n#pragma once\n",
     "// per-sample rule, each run of frames joined to the run before when it follows on without a break. It needs no\n"
     "// trigger and no trace; its length is in seconds of capture (or infinite). The frames it holds (persist_xy_held)\n"
     "// are those of the last `length` seconds, counted by frame number so that frames lost at a break are left out\n"
     "// (framework_plan.md, Section 76.9).\n#pragma once\n"),
    ("constexpr uint32_t kPersistMaxChannels = 8;  // the first channels of the stream at most\n",
     "constexpr uint32_t kPersistMaxChannels = 8;  // the first channels of the stream at most\n"
     "constexpr uint32_t kPersistXySpans = 128;    // PERSIST_XY: spans of frame numbers without a break, for persist_xy_held\n"),
    ("    uint32_t x_channel, y_channel;\n    float x_min, x_max;\n};\n",
     "    uint32_t x_channel, y_channel;\n    float x_min, x_max;\n"
     "    double rate;  // PERSIST_XY: the stream's frames per second, for the frames of the last length seconds (0: unknown)\n"
     "};\n"),
    ("    bool xy_have_last;    // PERSIST_XY: the latest frame's column and row, to join the next run to it\n"
     "    double xy_last_x, xy_last_y;\n};\n",
     "    bool xy_have_last;    // PERSIST_XY: the latest frame's column and row, to join the next run to it\n"
     "    double xy_last_x, xy_last_y;\n"
     "    // PERSIST_XY: the spans of frame numbers counted without a break, xy_span_first[k] .. xy_span_end[k] - 1, a ring\n"
     "    // of xy_spans from the oldest at xy_span_at; the spans that end before the last `length` seconds are dropped\n"
     "    uint64_t xy_span_first[kPersistXySpans];\n"
     "    uint64_t xy_span_end[kPersistXySpans];\n"
     "    uint32_t xy_span_at, xy_spans;\n};\n"),
    ("bool persist_add_xy(Persist* p, const float* frames, uint32_t stride, uint64_t first_index, uint64_t n, double u,\n"
     "                    bool joined);\n",
     "bool persist_add_xy(Persist* p, const float* frames, uint32_t stride, uint64_t first_index, uint64_t n, double u,\n"
     "                    bool joined);\n\n"
     "// PERSIST_XY: the frames the picture holds. With a length in seconds and the stream's rate, the frames counted whose\n"
     "// numbers lie within the last round(length * rate) before the latest frame counted, so that the frames lost at a\n"
     "// break are left out (framework_plan.md, Eq. 291); with an infinite length or no rate, every frame counted since the\n"
     "// last clear (records). Up to kPersistXySpans breaks within one length are told apart; beyond that the two oldest\n"
     "// spans are taken as one, counting the frames lost between them.\n"
     "uint64_t persist_xy_held(const Persist* p);\n"),
]

XY_HELPERS = (
    "// PERSIST_XY: the frames of the last `length` seconds, round(length * rate), or 0 when the length is infinite or the\n"
    "// rate unknown.\n"
    "static uint64_t xy_window(const Persist* p) {\n"
    "    if (!(p->cfg.length > 0.0) || !(p->cfg.rate > 0.0)) return 0;\n"
    "    return static_cast<uint64_t>(std::llround(p->cfg.length * p->cfg.rate));\n"
    "}\n\n"
    "static uint32_t xy_newest(const Persist* p) { return (p->xy_span_at + p->xy_spans - 1) % kPersistXySpans; }\n\n"
    "// PERSIST_XY: the frame numbers first .. first + n - 1 counted. They grow the newest span when they follow it, or open\n"
    "// a span of their own after a break; numbers lower than the newest span's end (a stream counted afresh) start the\n"
    "// spans again. The spans that end before the last `length` seconds, reckoned from this run's end, are dropped; with\n"
    "// the ring full the two oldest are taken as one.\n"
    "static void xy_span_add(Persist* p, uint64_t first, uint64_t n) {\n"
    "    const uint64_t end = first + n, w = xy_window(p);\n"
    "    if (p->xy_spans > 0 && first < p->xy_span_end[xy_newest(p)]) p->xy_spans = 0;\n"
    "    while (w > 0 && end > w && p->xy_spans > 0 && p->xy_span_end[p->xy_span_at] <= end - w) {\n"
    "        p->xy_span_at = (p->xy_span_at + 1) % kPersistXySpans;\n"
    "        --p->xy_spans;\n"
    "    }\n"
    "    if (p->xy_spans > 0 && first == p->xy_span_end[xy_newest(p)]) {\n"
    "        p->xy_span_end[xy_newest(p)] = end;\n"
    "        return;\n"
    "    }\n"
    "    if (p->xy_spans == kPersistXySpans) {  // full: the two oldest as one, the frames lost between them counted\n"
    "        const uint32_t second = (p->xy_span_at + 1) % kPersistXySpans;\n"
    "        p->xy_span_first[second] = p->xy_span_first[p->xy_span_at];\n"
    "        p->xy_span_at = second;\n"
    "        --p->xy_spans;\n"
    "    }\n"
    "    const uint32_t k = (p->xy_span_at + p->xy_spans) % kPersistXySpans;\n"
    "    p->xy_span_first[k] = first;\n"
    "    p->xy_span_end[k] = end;\n"
    "    ++p->xy_spans;\n"
    "}\n\n")
XY_HELD = (
    "\nuint64_t persist_xy_held(const Persist* p) {\n"
    "    if (!(p->cfg.flags & PERSIST_XY)) return 0;\n"
    "    const uint64_t w = xy_window(p);\n"
    "    if (w == 0) return p->records;  // an infinite length: every frame since the last clear\n"
    "    if (p->xy_spans == 0) return 0;\n"
    "    const uint64_t end = p->xy_span_end[xy_newest(p)], lo = end > w ? end - w : 0;\n"
    "    uint64_t held = 0;\n"
    "    for (uint32_t k = 0; k < p->xy_spans; ++k) {\n"
    "        const uint32_t i = (p->xy_span_at + k) % kPersistXySpans;\n"
    "        const uint64_t a = std::max(p->xy_span_first[i], lo);\n"
    "        if (p->xy_span_end[i] > a) held += p->xy_span_end[i] - a;\n"
    "    }\n"
    "    return std::min(held, p->records);\n"
    "}\n")
ADD_XY_DEF = ("bool persist_add_xy(Persist* p, const float* frames, uint32_t stride, uint64_t first_index, uint64_t n, double u,\n"
              "                    bool joined) {\n")
FADE_DEF = ("double persist_fade(const Persist* p, double now_s) {\n"
            "    if (!(p->cfg.flags & PERSIST_SECONDS) || p->records == 0 || now_s <= p->last_u) return 1.0;\n"
            "    return std::exp(-p->lambda * (now_s - p->last_u));\n}\n")
E["engine/src/persistence.cpp"] = [
    ("    p->xy_have_last = false;\n    ++p->generation;\n}\n",
     "    p->xy_have_last = false;\n    p->xy_span_at = p->xy_spans = 0;\n    ++p->generation;\n}\n"),
    (ADD_XY_DEF, XY_HELPERS + ADD_XY_DEF),
    ("    p->records += n;  // an X-Y picture counts frames\n    return true;\n}\n",
     "    p->records += n;  // an X-Y picture counts frames\n    xy_span_add(p, first_index, n);\n    return true;\n}\n"),
    (FADE_DEF, FADE_DEF + XY_HELD),
]
E["engine/src/live.cpp"] = [
    ("    PersistConfig c = *cfg;\n"
     "    c.flags |= PERSIST_PER_SAMPLE | PERSIST_SECONDS;  // the X-Y picture counts each interval, its length in seconds\n",
     "    PersistConfig c = *cfg;\n"
     "    c.flags |= PERSIST_PER_SAMPLE | PERSIST_SECONDS;  // the X-Y picture counts each interval, its length in seconds\n"
     "    c.rate = L->fs;  // the stream's rate, for the frames of the last length seconds (persist_xy_held)\n"),
    ("    info.tag = L->xy_tag;\n",
     "    info.tag = L->xy_tag;\n    info.frames_held = persist_xy_held(p);\n"),
]
E["engine/src/results_layout.h"] = [
    ("// may have any number of points, plan Section 57. Version 7 added slot 10 (the X-Y picture, kind 11) after the others,\n"
     "// plan Section 76.7.\nconstexpr uint32_t kResultsLayoutVersion = 7;\n",
     "// may have any number of points, plan Section 57. Version 7 added slot 10 (the X-Y picture, kind 11) after the others,\n"
     "// plan Section 76.7. Version 8 added PersistResultInfo's frames_held, the frames an X-Y picture holds, plan Section\n"
     "// 76.9.\nconstexpr uint32_t kResultsLayoutVersion = 8;\n"),
    ("    uint32_t end_row;        // byte outside them is 0 (persistence.h, persist_rows); 0 and 0 when none\n};\n"
     "static_assert(sizeof(PersistResultInfo) == 72);  // within the 104 bytes from byte 152 of the buffer header\n",
     "    uint32_t end_row;        // byte outside them is 0 (persistence.h, persist_rows); 0 and 0 when none\n"
     "    // The X-Y picture (PERSIST_XY): the frames it holds, those of the last `length` seconds by frame number, the frames\n"
     "    // lost at a break left out, or every frame since the last clear with an infinite length (persist_xy_held); 0 in\n"
     "    // the scope's pictures.\n"
     "    uint64_t frames_held;\n};\n"
     "static_assert(sizeof(PersistResultInfo) == 80);  // within the 104 bytes from byte 152 of the buffer header\n"),
]
E["engine/diagnostics/layout_dump.cpp"] = [
    ("    F(PersistResultInfo, first_row); F(PersistResultInfo, end_row);\n",
     "    F(PersistResultInfo, first_row); F(PersistResultInfo, end_row); F(PersistResultInfo, frames_held);\n"),
]
E["engine/diagnostics/dsp_checks.cpp"] = [
    ("    check(\"the fade 2 s after the latest run, 1/255\", persist_fade(&p, 5.0) * 255.0, 1.0, 1e-12);\n",
     "    check(\"the fade 2 s after the latest run, 1/255\", persist_fade(&p, 5.0) * 255.0, 1.0, 1e-12);\n"
     "    // The frames the picture holds (persist_xy_held, plan Eq. 291): with a length of 2 s at the stream's 48 000 frames\n"
     "    // a second, those numbered within the last 96 000 before the latest frame counted, the frames lost at a break left\n"
     "    // out; pieces of 480 frames, 3 s of them unless the case says otherwise.\n"
     "    pc.rate = kFs;\n"
     "    check(\"frames held: length 2 s at 48 kHz set (1 = yes)\", persist_set(&p, &pc, 2), 1, 0);\n"
     "    const auto feed = [&](uint32_t pieces, uint32_t lost) {  // pieces 0 .. pieces - 1, all but the piece `lost`\n"
     "        for (uint32_t k = 0; k < pieces; ++k)\n"
     "            if (k != lost) persist_add_xy(&p, fr.data(), 2, 480ull * k, 480, 480.0 * (k + 1) / kFs, true);\n"
     "    };\n"
     "    const auto held = [&]() { return static_cast<double>(persist_xy_held(&p)); };\n"
     "    feed(300, 300);\n"
     "    check(\"frames held: 3 s of input, those of the last 2 s (frames)\", held(), 96000, 0);\n"
     "    check(\"  and the frames counted, all 3 s (frames)\", static_cast<double>(p.records), 144000, 0);\n"
     "    persist_clear(&p);\n"
     "    feed(300, 250);\n"
     "    check(\"frames held: a piece lost 0.49 s before the end, within the 2 s: left out (frames)\", held(), 95520, 0);\n"
     "    persist_clear(&p);\n"
     "    feed(300, 50);\n"
     "    check(\"frames held: a piece lost 2.49 s before the end, before the 2 s: all 96 000 (frames)\", held(), 96000, 0);\n"
     "    persist_clear(&p);\n"
     "    feed(100, 100);\n"
     "    check(\"frames held: 1 s of input, shorter than the length: all of it (frames)\", held(), 48000, 0);\n"
     "    persist_clear(&p);\n"
     "    for (uint32_t k = 0; k < 300; k += 2)  // every other piece lost: 100 spans of 480 within the last 2 s\n"
     "        persist_add_xy(&p, fr.data(), 2, 480ull * k, 480, 480.0 * (k + 1) / kFs, true);\n"
     "    check(\"frames held: every other piece lost, 100 spans within the 2 s (frames)\", held(), 48000, 0);\n"
     "    persist_clear(&p);\n"
     "    feed(300, 300);\n"
     "    persist_add_xy(&p, fr.data(), 2, 0, 480, 3.01, true);  // the frame numbers start again\n"
     "    check(\"frames held: frame numbers that start again are counted from there (frames)\", held(), 480, 0);\n"
     "    pc.length = 0.0;\n"
     "    check(\"frames held: infinite length set (1 = yes)\", persist_set(&p, &pc, 2), 1, 0);\n"
     "    feed(300, 300);\n"
     "    check(\"frames held: an infinite length holds every frame since the clear (frames)\", held(), 144000, 0);\n"
     "    persist_clear(&p);\n"
     "    check(\"frames held: none after a clear (frames)\", held(), 0, 0);\n"),
]
E["engine/diagnostics/core_checks.cpp"] = [
    ("    check(\"X-Y picture: frames counted, the whole second\", static_cast<double>(info.records), 48000, 0);\n",
     "    check(\"X-Y picture: frames counted, the whole second\", static_cast<double>(info.records), 48000, 0);\n"
     "    check(\"X-Y picture: frames held, with an infinite length every frame counted\",\n"
     "          static_cast<double>(info.frames_held), 48000, 0);\n"
     "    check(\"X-Y picture: the stream's rate taken for the frames of the last length (frames a second)\", L.xy.cfg.rate,\n"
     "          48000, 0);\n"),
]
E["gateway/src/main_page.cpp"] = [
    ("    // The message's layout with these fields: bit 17 of the header's flags, the second of the gateway's own (Section\n"
     "    // 8: bits 0 to 15 are the engine's result flags, bit 16 the zero-run coding, bit 18 deflate).\n"
     "    constexpr uint32_t kFlagFadeRows = 1u << 17;\n",
     "    // The message's layout with these fields: bit 17 of the header's flags, the second of the gateway's own (Section\n"
     "    // 8: bits 0 to 15 are the engine's result flags, bit 16 the zero-run coding, bit 18 deflate); bit 19 on an X-Y\n"
     "    // picture, which also carries the frames it holds.\n"
     "    constexpr uint32_t kFlagFadeRows = 1u << 17, kFlagFramesHeld = 1u << 19;\n"
     "    const uint32_t held_flag = kind == static_cast<uint32_t>(KIND_XY_PERSIST) ? kFlagFramesHeld : 0u;\n"),
    ("                                  g_scratch.h.flags | (coded ? FLAG_ZERO_RUNS : 0u) | (deflated ? FLAG_DEFLATE : 0u) |\n"
     "                                      kFlagFadeRows,\n",
     "                                  g_scratch.h.flags | (coded ? FLAG_ZERO_RUNS : 0u) | (deflated ? FLAG_DEFLATE : 0u) |\n"
     "                                      kFlagFadeRows | held_flag,\n"),
    ("    bin_append_u32(&data, std::min(info.end_row, h));\n    if (deflated)\n",
     "    bin_append_u32(&data, std::min(info.end_row, h));\n"
     "    // then (bit 19) the frames the X-Y picture holds: those of the last length seconds, or every frame since the last\n"
     "    // clear with an infinite length (PersistResultInfo's frames_held; interfaces.md, Section 33.5)\n"
     "    if (held_flag) bin_append_f64(&data, static_cast<double>(info.frames_held));\n"
     "    if (deflated)\n"),
]
E["frontend/web/app.js"] = [
    ("const FLAG_DEFLATE = 1 << 18;    // a persistence picture's bytes are deflated (zlib format) after any zero-run coding\n",
     "const FLAG_DEFLATE = 1 << 18;    // a persistence picture's bytes are deflated (zlib format) after any zero-run coding\n"
     "const FLAG_FRAMES_HELD = 1 << 19;  // an X-Y picture carries the frames it holds (interfaces.md, Section 33.5)\n"),
    ("            at = 88;\n        }\n        f.arrived = persistClock();\n",
     "            at = 88;\n        }\n"
     "        // With bit 19 (an X-Y picture), then the frames the picture holds, a 64-bit float (Section 33.5).\n"
     "        f.framesHeld = null;\n"
     "        if (f.flags & FLAG_FRAMES_HELD) {\n"
     "            f.framesHeld = dv.getFloat64(at, true);\n"
     "            at += 8;\n"
     "        }\n"
     "        f.arrived = persistClock();\n"),
    ("                           rowFirst: f.rowFirst, rowEnd: f.rowEnd, generation: f.generation, records: f.records,\n"
     "                           seq: f.seq, x0: f.x0, dx: f.dx}, location.origin, [bytes.buffer]);\n",
     "                           rowFirst: f.rowFirst, rowEnd: f.rowEnd, generation: f.generation, records: f.records,\n"
     "                           framesHeld: f.framesHeld, seq: f.seq, x0: f.x0, dx: f.dx}, location.origin, [bytes.buffer]);\n"),
]
E["frontend/web/xy.js"] = [
    ("//                    fade, rate, rowFirst, rowEnd, generation, records, seq, x0, dx}\n",
     "//                    fade, rate, rowFirst, rowEnd, generation, records, framesHeld, seq, x0, dx}\n"),
    ("// The persistence's line: the frames the engine has counted into the picture of the settings in force; until that\n"
     "// picture comes, the gateway's or the engine's reply to the settings (the main page passes it on with the traces),\n"
     "// which says why when they were not taken.\n"
     "function showGrade() {\n"
     "    const msg = trace && trace.gradeMessage ? trace.gradeMessage : \"\";\n"
     "    let text = \"\";\n"
     "    if (grade && picture && picture.seq === grade.seq) text = `${Math.round(picture.records).toLocaleString(\"en-US\").replace(/,/g, \" \")} frames counted`;\n",
     "// The persistence's line: the frames the picture of the settings in force holds, as the engine counts them (its\n"
     "// frames_held; interfaces.md, Section 33.5): with a length in seconds those of the last length, with an infinite one\n"
     "// every frame since Clear or the last change of the settings; from a gateway without that count, the frames counted.\n"
     "// Until that picture comes, the gateway's or the engine's reply to the settings (the main page passes it on with the\n"
     "// traces), which says why when they were not taken.\n"
     "function showGrade() {\n"
     "    const msg = trace && trace.gradeMessage ? trace.gradeMessage : \"\";\n"
     "    let text = \"\";\n"
     "    if (grade && picture && picture.seq === grade.seq) {\n"
     "        const held = Number.isFinite(picture.framesHeld);\n"
     "        const frames = `${Math.round(held ? picture.framesHeld : picture.records).toLocaleString(\"en-US\").replace(/,/g, \" \")} frames`;\n"
     "        text = !held ? `${frames} counted` : grade.length_by === \"seconds\" ? `${frames} in the last ${grade.length} s`\n"
     "            : `${frames} since Clear`;\n"
     "    }\n"),
]
E["frontend/scm_client/layout.py"] = [
    ("RESULTS_VERSION = 7  # the results mapping (kResultsLayoutVersion); 3 added slot 8, harmonics, and 48 meter columns;\n",
     "RESULTS_VERSION = 8  # the results mapping (kResultsLayoutVersion); 3 added slot 8, harmonics, and 48 meter columns;\n"),
    ("# 7 added slot 10, the X-Y picture (kind 11), after the others, plan Section 76.7\n",
     "# 7 added slot 10, the X-Y picture (kind 11), after the others, plan Section 76.7\n"
     "# 8 added PersistResultInfo's frames_held, the frames an X-Y picture holds, plan Section 76.9\n"),
    ("    (\"first_row\", \"<u4\", 64), (\"end_row\", \"<u4\", 68)], 72)\n",
     "    (\"first_row\", \"<u4\", 64), (\"end_row\", \"<u4\", 68), (\"frames_held\", \"<u8\", 72)], 80)\n"),
]
E["frontend/checks/page_logic_check.js"] = [
    ("    check(\"X–Y grading: posted to this page's origin, its bytes handed over (1 = yes)\",\n"
     "          pm.origin === \"http://127.0.0.1:8765\" && pm.transfer && pm.transfer[0] === pm.m.bytes.buffer ? 1 : 0, 1, 0);\n"
     "    xyMessage({type: \"scm-xy-hello\", grade: null});\n",
     "    check(\"X–Y grading: posted to this page's origin, its bytes handed over (1 = yes)\",\n"
     "          pm.origin === \"http://127.0.0.1:8765\" && pm.transfer && pm.transfer[0] === pm.m.bytes.buffer ? 1 : 0, 1, 0);\n"
     "    check(\"X–Y grading: without bit 19, no frames held (1 = null)\", pm.m.framesHeld === null ? 1 : 0, 1, 0);\n"
     "    // With bit 19 the picture carries the frames it holds after the rows touched, a 64-bit float, and its bytes start\n"
     "    // at 96 (interfaces.md, Section 33.5).\n"
     "    const heldBuf = new ArrayBuffer(96 + coded.length), hv = new DataView(heldBuf);\n"
     "    new Uint8Array(heldBuf).set(new Uint8Array(picBuf, 0, 88));\n"
     "    hv.setUint32(12, (1 << 16) | (1 << 17) | (1 << 19), true);\n"
     "    hv.setFloat64(48, 9600, true);\n"
     "    hv.setFloat64(88, 96000, true);\n"
     "    new Uint8Array(heldBuf, 96).set(coded);\n"
     "    deliver(heldBuf);\n"
     "    const ph = xyPosted.at(-1);\n"
     "    check(\"X–Y grading: with bit 19 the frames held posted to the window, the bytes read after them (1 = yes)\",\n"
     "          ph !== pm && ph.m.framesHeld === 96000 && ph.m.records === 9600 && ph.m.bytes && ph.m.bytes.length === 32 &&\n"
     "          ph.m.bytes.every((v, i) => v === lit[i]) ? 1 : 0, 1, 0);\n"
     "    xyMessage({type: \"scm-xy-hello\", grade: null});\n"),
]
E["frontend/checks/xy_live_check.py"] = [
    ("  records: picture.records, x0: picture.x0, dx: picture.dx, fade: picture.fade, rate: picture.rate,\n",
     "  records: picture.records, framesHeld: picture.framesHeld, x0: picture.x0, dx: picture.dx,\n"
     "  fade: picture.fade, rate: picture.rate,\n"),
    ("            PR.check(\"frames counted per second: every frame of the input, its rate (within 5 %)\",\n"
     "                     abs(per_s / fs - 1) < 0.05,\n"
     "                     f\"{per_s:.0f} a second at {fs} Hz, from {len(pics)} pictures in 3 s\")\n",
     "            PR.check(\"frames counted per second: every frame of the input, its rate (within 5 %)\",\n"
     "                     abs(per_s / fs - 1) < 0.05,\n"
     "                     f\"{per_s:.0f} a second at {fs} Hz, from {len(pics)} pictures in 3 s\")\n"
     "            # The frames the picture holds (plan Section 76.9): with a length in seconds those of the last length, the\n"
     "            # rate times the length once the picture is older than that; with an infinite one every frame counted.\n"
     "            fh, gl = b[\"picture\"].get(\"framesHeld\"), b[\"grade\"]\n"
     "            want = fs * gl[\"length\"] if gl.get(\"length_by\") == \"seconds\" else b[\"picture\"][\"records\"]\n"
     "            PR.check(\"frames held: the rate times the length, or every frame counted when infinite (within 1 %)\",\n"
     "                     fh is not None and want > 0 and abs(fh / want - 1) < 0.01,\n"
     "                     f\"{fh} held, {want:.0f} expected ({gl.get('length_by')}, {gl.get('length')} s, {fs} Hz)\")\n"),
]

IF = "notes/framework/interfaces.md"
E[IF] = [
    ("| 8 | `layout_version` | 32-bit unsigned | 4 (version 2 added the fields from offset 128 of the result buffer;",
     "| 8 | `layout_version` | 32-bit unsigned | 8 (version 2 added the fields from offset 128 of the result buffer;"),
    ("version 7 added slot 10, `xy_persist`, after the others, Section 33.5). The current version is 7 |",
     "version 7 added slot 10, `xy_persist`, after the others, Section 33.5; version 8 added `PersistResultInfo`'s "
     "`frames_held`, Sections 24.4 and 33.5). The current version is 8 |"),
    ("bit 18, persistence picture: its bytes (zero-run coded when bit 16 is set) are deflated in the zlib format, to be "
     "inflated first (Section 24.5) |",
     "bit 18, persistence picture: its bytes (zero-run coded when bit 16 is set) are deflated in the zlib format, to be "
     "inflated first (Section 24.5); bit 19, X-Y picture: the frames it holds follow the rows touched as a 64-bit float, "
     "and its bytes start at 96 (Sections 24.5 and 33.5) |"),
    ("Bytes 152 to 223 of the buffer header hold `PersistResultInfo`",
     "Bytes 152 to 231 of the buffer header hold `PersistResultInfo`"),
    ("When the header's `flags` has bit 18 (262144) set, the bytes after the header and its fields, as bits 16 and 17\n",
     "When the header's `flags` has bit 19 (524288) set, which the gateway does on the X-Y pictures of kind 9 alone\n"
     "(Section 33.5), 8 bytes more follow those of bit 17: the frames the picture holds (the slot's `frames_held`) as a\n"
     "64-bit float at offset 88, and the bytes then start at offset 96. The count is a field, never coded or deflated\n"
     "with the bytes.\n\n"
     "When the header's `flags` has bit 18 (262144) set, the bytes after the header and its fields, as bits 16 and 17\n"),
    ("`PersistResultInfo` at byte 152 as in Section 24.4, with `records` the frames counted and `skipped` and `dropped` 0.\n",
     "`PersistResultInfo` at byte 152 as in Section 24.4, with `records` the frames counted since the last clear,\n"
     "`frames_held` (layout version 8) the frames the picture holds, and `skipped` and `dropped` 0.\n"),
    ("weights are in seconds of capture. The slot is published as the persistence slot is (Section 24.4).\n",
     "weights are in seconds of capture. The slot is published as the persistence slot is (Section 24.4).\n\n"
     "The frames held (`persist_xy_held`, plan Eq. 291) are those of the last $L$ seconds by frame number: of the frames\n"
     "numbered $m - \\mathrm{round}(L f_s)$ to $m - 1$, $m$ the number after the latest frame counted and $f_s$ the\n"
     "stream's rate, those counted, so that the frames lost at a break are left out. Without a break and once the picture\n"
     "is older than $L$ they are $\\mathrm{round}(L f_s)$, 96 000 at 48 kHz and 2 s. With an infinite length they are every\n"
     "frame counted since the last clear, `records`.\n"),
    ("kind 7 (Section 24.5) with `channels` 1 and the window's `seq`, sent only when they carry the latest tag. A picture sent\n",
     "kind 7 (Section 24.5) with `channels` 1, the window's `seq` and bit 19 set: the frames held follow the rows touched as\n"
     "a 64-bit float, and the bytes start at offset 96. They are sent only when they carry the latest tag. A picture sent\n"),
    ("| `generation`, `records` | As the slot has them |\n",
     "| `generation`, `records`, `framesHeld` | As the slot has them (`framesHeld` its `frames_held`; null from a gateway "
     "without bit 19) |\n"),
    ("the fade stops while the plots are held. With the persistence on, a trace of minima and maxima sets only the auto\n"
     "ranges.\n",
     "the fade stops while the plots are held. With the persistence on, a trace of minima and maxima sets only the auto\n"
     "ranges. The persistence panel's line gives the frames that picture holds: \"96 000 frames in the last 2 s\" with a\n"
     "length in seconds, \"1 234 567 frames since Clear\" with an infinite one (Clear and every change of the settings\n"
     "start a new picture), and \"N frames counted\", the `records`, from a gateway that sends no frames held.\n"),
]

PLAN = "notes/framework/framework_plan.md"
PLAN_ANCHOR = "## 77. Runs of exact zeros on a live input are flagged as a suspicion\n"
PLAN_TEXT = r"""### 76.9 The persistence line counts the frames the picture holds

The line under the persistence panel's settings counted every frame since On, Clear or a change of the settings (the
slot's `records`) also with a length of 0.5, 2 or 10 s, while the picture fades each frame to 1/255 of a fresh one
over that length (Section 76.7): after a minute at 48 kHz with the default 2 s it read 2 880 000 frames for a picture
drawn almost wholly from the last 2 s. The user decided that the line gives the frames the picture actually holds and,
of two counts that suit a picture that fades, chose the frames of the last length, counted in the engine by frame
number:

$$N_\mathrm{held} = \sum_k \max\left(0,\; b_k - \max\left(a_k,\; m - \mathrm{round}(L f_s)\right)\right) \tag{291}$$

where the frames of span $k$, counted without a break, are numbered $a_k$ to $b_k - 1$, $m$ is the number after the
latest frame counted, $L$ the length (s) and $f_s$ the stream's rate (frames per second). Frames lost at a break lie
in no span and are left out. With no break and a picture older than $L$, the sum is the last
$\mathrm{round}(L f_s)$ frames: at 48 kHz and the default 2 s, $\mathrm{round}(2 \times 48\,000) = 96\,000$ frames;
a picture younger than $L$ holds every frame counted. With an infinite length the line gives every frame counted
since the last clear, the slot's `records`.

The other count weighs each frame by its share of the picture, $e^{-\lambda a}$ for a frame of age $a$ with
$\lambda = \ln 255 / L$ (Section 76.7). Over a steady input it settles at
$f_s \int_0^\infty e^{-\lambda a}\,da = f_s / \lambda = L f_s / \ln 255$, at 48 kHz and 2 s
$2 \times 48\,000 / 5.5413 = 17\,325$ frames: the picture's content in fresh frames, which does not read as a span of
input. It was not taken.

The engine keeps the spans of frame numbers it counts (`persist_xy_held`, `engine/src/persistence.cpp`): a run of
frames that follows the newest span grows it, a run after a break opens a span of its own, numbers lower than the
newest span's end (a stream counted afresh) start the spans again, and the spans that end before the last $L$ seconds
are dropped as frames come. The ring holds 128 spans; with more breaks than that within one length the two oldest
are taken as one, counting the frames lost between them. The live processor gives the stream's rate with the settings
(`PersistConfig.rate`) and publishes the count as `PersistResultInfo.frames_held` at byte 224 of the buffer header,
results layout version 8. The gateway sends it on every X-Y picture, with bit 19 of the message's flags, as a 64-bit
float after the rows touched, and the window's line reads "96 000 frames in the last 2 s" with a length in seconds
and "1 234 567 frames since Clear" with an infinite one; from a gateway without the count it reads "N frames counted"
as before (interfaces.md, Sections 24.4, 24.5 and 33.5). Table 172 lists the checks.

*Table 172. The checks of the frames held, Eq. (291), at 48 kHz with a length of 2 s unless the row says otherwise.*

| Check | Case | Result |
|---|---|---|
| `dsp_checks`, `check_xy_persistence` | 3 s in pieces of 480 frames | 96 000 held of 144 000 counted |
| | A piece lost 0.49 s before the end, within the 2 s | 95 520 |
| | A piece lost 2.49 s before the end, before the 2 s | 96 000 |
| | 1 s, shorter than the length | 48 000 |
| | Every other piece lost: 100 spans within the 2 s | 48 000 |
| | Frame numbers that start again after 3 s | 480, the new run |
| | An infinite length; then a clear | 144 000; 0 |
| `core_checks`, `check_live_xy_persist` | The live processor's picture of 1 s, infinite length | 48 000 held; the rate 48 000 taken |
| `frontend/checks/page_logic_check.js` | A picture of kind 9 with bit 19 | The count posted to the window, the bytes read from offset 96 |
| `frontend/checks/xy_live_check.py` (live; not run) | The tone through the default devices | Held within 1 % of the rate times the length |

"""
README = "notes/framework/scripts_archive/README.md"
ROW_AFTER_START = "| `frontend_edits/edit_clip_badge_reset.py` |"
ROW = ("| `frontend_edits/xy_frames_held.py` | The X–Y picture's frames held (plan Section 76.9, Eq. 291, Table 172): "
       "`persist_xy_held` and `PersistConfig.rate` in the engine's persistence, `PersistResultInfo.frames_held` and "
       "results layout version 8, the live processor's rate and count, the gateway's bit 19 on X-Y pictures, the main "
       "page's parsing and relay, the window's line, `layout.py` and `layout_dump.cpp`; checks in `dsp_checks.cpp`, "
       "`core_checks.cpp`, `page_logic_check.js` and `xy_live_check.py`; `interfaces.md` Sections 8, 10, 24.4, 24.5 and "
       "33.5. Run from the repository root. | Historical |")
LIVE_DOC_OLD = ("the frames counted per second against the input's rate, every sample of the newest trace on a lit pixel of the\n"
                "picture,")
LIVE_DOC_NEW = ("the frames counted per second against the input's rate, the frames it holds against the rate times its length,\n"
                "every sample of the newest trace on a lit pixel of the picture,")


def load(rel):
    raw = (ROOT / rel).read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    if crlf and raw.count("\n") != crlf:
        sys.exit(f"{rel}: mixed line endings; nothing written")
    return raw.replace("\r\n", "\n"), "\r\n" if crlf else "\n"


def rewrap_docstring_paragraph(text):
    """xy_live_check.py: the docstring's second paragraph with its sentence on the frames held, wrapped at 120."""
    start = text.index("It starts the engine")
    end = text.index("\n\n", start)
    para = " ".join(text[start:end].split())
    old = " ".join(LIVE_DOC_OLD.split())
    if para.count(old) != 1:
        sys.exit("xy_live_check.py: the docstring's sentence not found once; nothing written")
    para = para.replace(old, " ".join(LIVE_DOC_NEW.split()))
    wrapped = "\n".join(textwrap.wrap(para, width=120, break_long_words=False, break_on_hyphens=False))
    return text[:start] + wrapped + text[end:]


def main():
    out = {}
    for rel, edits in E.items():
        text, eol = load(rel)
        for old, new in edits:
            n = text.count(old)
            if n != 1:
                sys.exit(f"{rel}: a passage found {n} times, expected 1:\n{old[:110]}\nnothing written")
            text = text.replace(old, new)
        if rel == "frontend/checks/xy_live_check.py":
            text = rewrap_docstring_paragraph(text)
        out[rel] = (text, eol)
    text, eol = load(PLAN)
    if re.search(r"\\tag\{291\}", text) or "*Table 172." in text:
        sys.exit("plan: Eq. 291 or Table 172 is taken already; nothing written")
    if text.count(PLAN_ANCHOR) != 1:
        sys.exit("plan: the heading of Section 77 not found once; nothing written")
    out[PLAN] = (text.replace(PLAN_ANCHOR, PLAN_TEXT + PLAN_ANCHOR), eol)
    text, eol = load(README)
    lines = text.split("\n")
    at = [k for k, l in enumerate(lines) if l.startswith(ROW_AFTER_START)]
    if len(at) != 1 or any(l.startswith("| `frontend_edits/xy_frames_held.py`") for l in lines):
        sys.exit("README: the row to follow not found once, or this row is there already; nothing written")
    lines.insert(at[0] + 1, ROW)
    out[README] = ("\n".join(lines), eol)
    for rel, (text, eol) in out.items():
        (ROOT / rel).write_bytes(text.replace("\n", eol).encode("utf-8"))
        print(f"{rel}: written")


if __name__ == "__main__":
    main()

"""The clip test of a measured window and the automatic level's share of clipped samples take the input's sample
format, so that the positive rail of a 16-bit input counts (the comment pass found that a single threshold of
0.99999 lay above it, 32767 / 32768 = 0.999969).

As applied (inline, in this order; kept here as the record):
- engine/src/sample.h: sample_at_full_scale(x, format) added by hand after the SampleFormat enum (int16: the rail
  codes +32767/32768 and -1; other formats |x| >= 0.99999; a NaN counts).
- engine/src/fra_run.h: FraRun::input_format added by hand after filtered_input.
- the passages below, then three long lines of fra_run.cpp wrapped to 120 columns by hand.
Run from the repository root; refuses unless each passage occurs as often as given.
"""
import sys

FRA_RUN_FN_OLD = """// A window is clipped when any sample of the channel reaches |x| >= 0.99999, 1 - 1e-5 of full scale (-0.000087 dBFS),
// so that a sample at either rail of a 24- or 32-bit stream counts. On a 16-bit stream the positive rail is
// 32767 / 32768 = 0.999969 (engine/src/sample.cpp scales int16 by 1 / 32768), below the threshold, so there only the
// negative rail counts; engine/src/ingest.cpp's clip counter takes 32767 / 32768 as the int16 rail, this test does
// not. auto_level.h's auto_level_share uses the same threshold.
bool clipped(const std::vector<float>& data, uint32_t stride, uint32_t channel) {
    for (size_t i = channel; i < data.size(); i += stride)
        if (!(std::abs(data[i]) < 0.99999f)) return true;
    return false;
}
"""
FRA_RUN_FN_NEW = """// A window is clipped when any sample of the channel stands at full scale by the input's format
// (sample_at_full_scale, sample.h): for a 16-bit input its two rail codes, +32767 / 32768 and -1, and for the other
// formats |x| >= 0.99999, 1 - 1e-5 of full scale (-0.000087 dBFS), so that a sample at either rail of a 24- or 32-bit
// stream counts. The format is the run's input_format, which the caller sets; until it took the format, this test
// used 0.99999 for every format and so missed the positive rail of a 16-bit input, 32767 / 32768 = 0.999969.
// auto_level.h's auto_level_share counts its share with the same rule.
bool clipped(const std::vector<float>& data, uint32_t stride, uint32_t channel, uint32_t format) {
    for (size_t i = channel; i < data.size(); i += stride)
        if (sample_at_full_scale(data[i], format)) return true;
    return false;
}
"""

EDITS = {
    "engine/src/fra_run.cpp": [
        (FRA_RUN_FN_OLD, FRA_RUN_FN_NEW, 1),
        ("clipped(captured, in_ch, info.response_channel)",
         "clipped(captured, in_ch, info.response_channel, run.input_format)", 4),
        ("clipped(captured, in_ch, alignment_channel)", "clipped(captured, in_ch, alignment_channel, run.input_format)", 1),
        ("clipped(captured, in_ch, static_cast<uint32_t>(info.reference_channel))",
         "clipped(captured, in_ch, static_cast<uint32_t>(info.reference_channel), run.input_format)", 3),
        ("clipped(data, channels, info.response_channel)",
         "clipped(data, channels, info.response_channel, run.input_format)", 2),
        ("clipped(data, channels, trigger)", "clipped(data, channels, trigger, run.input_format)", 1),
        ("auto_level_share(captured.data() + info.response_channel, in_ch, dwell)",
         "auto_level_share(captured.data() + info.response_channel, in_ch, dwell, run.input_format)", 1),
        ("auto_level_share(captured.data() + alignment_channel, in_ch, dwell)",
         "auto_level_share(captured.data() + alignment_channel, in_ch, dwell, run.input_format)", 1),
    ],
    "engine/src/auto_level.h": [
        ("inline double auto_level_share(const float* data, uint32_t stride, uint64_t frames) {",
         "inline double auto_level_share(const float* data, uint32_t stride, uint64_t frames, uint32_t format) {", 1),
        ("        if (!(std::abs(data[i * stride]) < 0.99999f)) ++n;",
         "        if (sample_at_full_scale(data[i * stride], format)) ++n;", 1),
        ("#include <limits>\n", "#include <limits>\n\n#include \"sample.h\"\n", 1),
    ],
    "engine/apps/engine_main.cpp": [
        ("                fra.filtered_input = use_filtered;  // before the worker starts: its partial results carry the flag\n",
         "                fra.filtered_input = use_filtered;  // before the worker starts: its partial results carry the flag\n"
         "                // the capture's sample format, for the clip test of a measured window (sample_at_full_scale: a 16-bit\n"
         "                // input's positive rail reads 32767 / 32768)\n"
         "                fra.input_format = in.ws.format;\n", 1),
        ("                fra.filtered_input = use_filtered;\n                fra.keys = fra_keys();\n",
         "                fra.filtered_input = use_filtered;\n                fra.input_format = in.ws.format;  // as above\n"
         "                fra.keys = fra_keys();\n", 1),
    ],
    "engine/diagnostics/dsp_checks.cpp": [
        ("auto_level_from_share(auto_level_share(x.data(), 1, x.size())), 2.0, 0.01);",
         "auto_level_from_share(auto_level_share(x.data(), 1, x.size(), FMT_F32)), 2.0, 0.01);", 1),
    ],
    "gateway/src/sweeper.cpp": [
        ("                  std::string* why, double* shares = nullptr) {",
         "                  std::string* why, double* shares = nullptr, uint32_t in_format = FMT_UNKNOWN) {", 1),
        ("            if (!measure_step(plan, rec, raw, flt, first, end, &why, shares)) {",
         "            if (!measure_step(plan, rec, raw, flt, first, end, &why, shares, in_format)) {", 1),
    ],
}
# Also applied with the passages above: the comments of auto_level_share and measure_step rewritten for the format,
# the 16-bit checks added after the +2 dBFS sine check in dsp_checks.cpp, the two auto_level_share calls of
# sweeper.cpp given in_format, and the sweep's in_format read under the lock from gw_slot(gw_input_slot())->
# device_format before its streams are opened (see the commit's diff for the exact text).

for path, edits in EDITS.items():
    raw = open(path, "rb").read().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    for old, new, n in edits:
        if text.count(old) != n:
            sys.exit(f"refused: {path}: a passage found {text.count(old)} times, not {n}: {old[:60]!r}")
        text = text.replace(old, new)
    open(path, "wb").write((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("edited", path)

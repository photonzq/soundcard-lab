"""The least hop of nfft/32 the user chose for C25 (framework_plan.md, Section 132.4): an overlap above 31/32 is refused
with a reason everywhere. engine/src/spectrum.h holds the rule (kWelchMaxOverlap, welch_overlap_ok), which the gateway
compiles too; the engine's spectrum command refuses beyond it for every client; the gateway refuses the whole spectrum
message with the reason in spectrum.message; a preset's spectrum section loads without its overlap, with a note.
Checks: dsp_checks (the rule and the hop it gives) and preset_check (the message, the reply, the preset's note). Each
edit replaces a text found exactly once; the files keep their line ends. Run from the repository's root.
"""
import pathlib

EDITS = {
    "engine/src/spectrum.h": [
        ("""// The most earlier segments the equivalent count follows the overlap with: the page's highest overlap, 96.875 %,
// needs 31; a smaller hop counts segments further back as independent.
constexpr uint32_t kOverlapLagsMax = 256;
""",
         """// The most earlier segments the equivalent count follows the overlap with: the highest overlap taken, 96.875 %,
// needs 31; a smaller hop would count segments further back as independent.
constexpr uint32_t kOverlapLagsMax = 256;
// The highest overlap the spectrum takes, 31/32, the pages' highest: the hop stays at least nfft/32 frames, which
// bounds the analysis on the engine's command thread and the overlap's copy, and keeps the equivalent count exact
// (framework_plan.md, Section 132). The engine refuses a higher one from any client, and the gateway, which compiles
// this header too, refuses it with the reason.
constexpr double kWelchMaxOverlap = 0.96875;
inline bool welch_overlap_ok(double overlap) { return overlap >= 0.0 && overlap <= kWelchMaxOverlap; }
"""),
    ],
    "engine/apps/engine_main.cpp": [
        ("""                if (!(overlap >= 0.0 && overlap < 1.0)) {  // the hop at least one frame (plan Section 57)
                    DETAIL("requested: overlap %g; allowed: 0 to below 1", overlap);
                    fail(r, &status, 3, "overlap out of range");
                    break;
                }
""",
         """                if (!welch_overlap_ok(overlap)) {  // the hop at least nfft/32 frames (plan Section 132)
                    DETAIL("requested: overlap %g; allowed: 0 to 0.96875, a hop of at least nfft/32 frames", overlap);
                    fail(r, &status, 3, "overlap out of range");
                    break;
                }
"""),
    ],
    "engine/diagnostics/dsp_checks.cpp": [
        ("""    check("hop for nfft 1000, overlap 1/3", welch_hop_from_overlap(1000, 1.0 / 3.0), 667, 0);
""",
         """    check("hop for nfft 1000, overlap 1/3", welch_hop_from_overlap(1000, 1.0 / 3.0), 667, 0);
    // The highest overlap taken, 31/32 (framework_plan.md, Section 132): taken at 31/32, refused above it, below 0 and
    // as NaN; at 31/32 the hop is nfft/32 at every length from 256 to 524 288 points.
    check("overlap 0.96875 taken (1 = taken)", welch_overlap_ok(0.96875) ? 1 : 0, 1, 0);
    check("overlap 0.97 refused (0 = refused)", welch_overlap_ok(0.97) ? 1 : 0, 0, 0);
    check("overlap 0.9999 refused (0 = refused)", welch_overlap_ok(0.9999) ? 1 : 0, 0, 0);
    check("overlap -0.1 refused (0 = refused)", welch_overlap_ok(-0.1) ? 1 : 0, 0, 0);
    check("overlap NaN refused (0 = refused)", welch_overlap_ok(std::numeric_limits<double>::quiet_NaN()) ? 1 : 0, 0, 0);
    {
        int differ = 0;
        for (uint32_t n = 256; n <= 524288; n *= 2)
            if (welch_hop_from_overlap(n, kWelchMaxOverlap) != n / 32) ++differ;
        check("at the highest overlap the hop is nfft/32, 256 to 524288 points (lengths that differ)", differ, 0, 0);
    }
"""),
    ],
    "gateway/src/main_page.cpp": [
        ("""static void spectrum_message(const Msg* m) {
    yyjson_mut_doc* d = SD();
    yyjson_mut_val* c = S("spectrum");
    const SpecKeys before = spec_keys(c);
""",
         """static void spectrum_message(const Msg* m) {
    yyjson_mut_doc* d = SD();
    yyjson_mut_val* c = S("spectrum");
    // An overlap above 31/32, beyond the pages' choices, refuses the whole message with the reason, so that nothing
    // changes: the hop stays at least nfft/32 frames, which bounds the engine's analysis on its command thread
    // (framework_plan.md, Section 132; the rule is the engine's, welch_overlap_ok).
    if (mhas(m, "overlap")) {
        const double o = mnum(m, "overlap", kNaN);
        if (!welch_overlap_ok(o)) {
            char given[48];
            if (std::isfinite(o))
                std::snprintf(given, sizeof(given), "%.6g %%", o * 100.0);
            else
                std::snprintf(given, sizeof(given), "not a number");
            say("spectrum", std::string("refused: overlap ") + given +
                                "; the spectrum takes 0 to 96.875 %, a hop of at least 1/32 of the FFT length");
            G->state_dirty = true;
            return;
        }
    }
    const SpecKeys before = spec_keys(c);
"""),
        ("""    // below 1: the hop stays at least one frame (plan Section 57)
    if (mhas(m, "overlap"))
        jset_num(d, c, "overlap", clampd(mnum(m, "overlap", before.overlap), 0.0, std::nextafter(1.0, 0.0)));
""",
         """    if (mhas(m, "overlap")) jset_num(d, c, "overlap", mnum(m, "overlap", before.overlap));  // taken above
"""),
    ],
    "gateway/src/preset.cpp": [
        ("""#include "server.h"
#include "sti_levels.h"
""",
         """#include "server.h"
#include "spectrum.h"  // the engine's rule for the spectrum's highest overlap (welch_overlap_ok)
#include "sti_levels.h"
"""),
        ("""        int set = 0;
        Out o("spectrum");
        keys(o.d, o.o, x, {"nfft", "window", "overlap", "average", "length_by", "count", "seconds", "cross", "invert",
                           "triggered", "reject_overload", "vector"});
""",
         """        int set = 0;
        Out o("spectrum");
        keys(o.d, o.o, x, {"nfft", "window", "average", "length_by", "count", "seconds", "cross", "invert",
                           "triggered", "reject_overload", "vector"});
        // an overlap above 31/32 would refuse the whole spectrum message: it is left out with a note, the section's
        // other settings loaded (framework_plan.md, Section 132)
        if (yyjson_val* ov = get(x, "overlap")) {
            if (yyjson_is_num(ov) && welch_overlap_ok(yyjson_get_num(ov))) {
                keys(o.d, o.o, x, {"overlap"});
            } else {
                char given[48];
                if (yyjson_is_num(ov))
                    std::snprintf(given, sizeof(given), "%.6g", yyjson_get_num(ov));
                else
                    std::snprintf(given, sizeof(given), "not a number");
                note("spectrum", std::string("the overlap left as it is: ") + given +
                                     " is outside 0 to 0.96875 (96.875 %), the most the spectrum takes");
            }
        }
"""),
    ],
    "gateway/checks/preset_check.cpp": [
        ("""// A generator row's outputs (framework_plan.md, Section 119)""",
         """// The highest overlap the spectrum takes, 31/32 (framework_plan.md, Section 132): a message above it is refused whole,
// with the reason in spectrum.message; 31/32 itself is taken; a preset's overlap above it is left out with a note while
// the section's other settings load.
void check_overlap_limit() {
    std::printf("the spectrum's highest overlap, 96.875 %% (plan Section 132)\\n");
    send(R"({"type":"spectrum","nfft":8192,"overlap":0.5})");
    send(R"({"type":"spectrum","nfft":4096,"overlap":0.9999})");
    check_text("overlap 0.9999: the whole message refused (nfft and overlap as they were)",
               field("/spectrum/nfft") + " " + field("/spectrum/overlap"), "8192 0.5");
    report(field("/spectrum/message").find("refused: overlap 99.99 %") != std::string::npos,
           "  the reason in spectrum.message (1 = said so)", field("/spectrum/message"),
           "\\"refused: overlap 99.99 %; the spectrum takes 0 to 96.875 %, a hop of at least 1/32 of the FFT length\\"");
    send(R"({"type":"spectrum","overlap":-0.1})");
    check_text("overlap -0.1: refused, the overlap as it was", field("/spectrum/overlap"), "0.5");
    send(R"({"type":"spectrum","overlap":0.96875})");
    check_text("overlap 0.96875, the pages' highest: taken", field("/spectrum/overlap"), "0.96875");
    std::vector<PresetLine> lines = load_text(R"({"format":"soundcard-preset","version":1,
        "sections":{"spectrum":{"nfft":16384,"overlap":0.99}}})");
    report(has_line(lines, "note", "the overlap left as it is: 0.99 is outside 0 to 0.96875"),
           "a preset's overlap 0.99: left out with a note (1 = said so)",
           has_line(lines, "note", "the overlap left as it is") ? "1" : "0", "1");
    check_text("  the section's other settings loaded, the overlap as it was",
               field("/spectrum/nfft") + " " + field("/spectrum/overlap"), "16384 0.96875");
    send(R"({"type":"spectrum","nfft":8192,"overlap":0.5})");
}

// A generator row's outputs (framework_plan.md, Section 119)"""),
        ("""    check_pulse_width();
    check_tables();
""",
         """    check_pulse_width();
    check_overlap_limit();
    check_tables();
"""),
    ],
}


def main():
    for path, edits in EDITS.items():
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if b"\0" in raw:
            raise SystemExit(f"{path}: a NUL byte, the file was read stale")
        crlf = b"\r\n" in raw
        text = raw.decode("utf-8").replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                raise SystemExit(f"{path}: not found once: {old[:80]!r}")
            text = text.replace(old, new)
        if crlf:
            text = text.replace("\n", "\r\n")
        p.write_bytes(text.encode("utf-8"))
        print("edited", path, len(edits))


if __name__ == "__main__":
    main()

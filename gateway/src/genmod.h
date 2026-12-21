// The modulation of the Generator page's rows (framework_plan.md, Section 100.11; interfaces.md, Section 42): per row
// ("tone0" .. "tone3", "source0" .. "source7") an amplitude part and an angle part as the page sets them, sent to the
// engine as code 88 (gen_mod.h) with the band each own modulator is limited to, sent again after a new engine, output
// stream or rate and after the row's carrier frequency changes, and sent as off while a Sweeps-page sweep borrows the
// row; the band rule's warning at -140 dBc (warn and play); the last reply per row. genfilter.cpp calls the parts.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "json.h"

// One part as the page sends it (interfaces.md, Section 42.1).
struct GmPart {
    std::string type;    // the amplitude part: "off", "am", "dsb" (the carrier suppressed); the angle part: "off",
                         // "pm", "fm"
    std::string source;  // "own" (the row's own oscillator), "row" (another row), "input"
    std::string shape;   // "sine", "triangle", "square", "sawtooth" (own)
    double depth;        // AM: m; PM: rad; FM: Hz; per FS for "row" and "input"
    double freq;         // own: Hz
    double phase_deg;    // own: at output frame 0
    std::string row;     // "row": the modulating row's slot
    int64_t input;       // "input": the input channel, from 1
    std::string ring;    // "input": "filtered" or "raw"
    double band_hz;      // the amplitude part by "row" or "input": the modulating signal's band as the user states it,
                         // Hz, for which a wave in the row makes room (0: not stated, half the band is taken; plan
                         // Section 129)
};

struct GmSetting {
    GmPart am, angle;
};

// ---- pure functions (also for gateway/checks/genmod_check.cpp) ---------------------------------------------------------

// A part read from a page's JSON object (null or missing: off); false with the reason for a value out of range.
bool gm_read_part(yyjson_val* v, bool angle, GmPart* out, std::string* why);
// The setting checked for row `slot` at rate fs, whose carrier is fc (0: the row has none) and whose kind is `kind`
// ("tone" or a source's kind); "" when good, else why it is refused.
std::string gm_check(const std::string& slot, const GmSetting& s, double fs, double fc, const std::string& kind);
// True if the settings take one another in a loop (slots: the rows' names, settings: theirs).
bool gm_loop(const std::vector<std::pair<std::string, GmSetting>>& rows);
// Code 88's arguments for a row whose carrier is fc (0: none). Each own modulator is limited to the band 0.45 fs - fc
// (0.45 fs without a carrier, at least 1 Hz); on a row that plays from its harmonics under amplitude modulation
// (`harmonic`: a wave, or a table played as one cycle), a triangle, square or sawtooth in the amplitude part takes half
// of 0.45 fs, at most that band, and leaves the rest to the wave's harmonics (plan Section 129). Another row or an input
// in the amplitude part is sent with its stated band, at most 0.45 fs, or half of 0.45 fs when none is stated.
void gm_command(const GmSetting& s, double fs, double fc, bool harmonic, std::vector<double>* args,
                std::vector<int64_t>* iargs);
// The band rule (plan Eqs. 395 and 497) at -140 dBc for a carrier fc: the highest line above the floor, Hz, of the own
// modulators' lines (the series cut at the band, as the engine plays them) about the fundamental, whose harmonics the
// engine keeps below 0.45 fs less the amplitude part's top line; a stated band counts as another row's or an input's top
// line in the amplitude part. NaN when nothing can be checked (no carrier, an angle part taking another row or an input,
// or an amplitude part taking one without a stated band).
double gm_top_line(const GmSetting& s, double fs, double fc, bool harmonic);
// The JSON object of a part, as the state and the presets carry it.
yyjson_mut_val* gm_part_json(yyjson_mut_doc* d, const GmPart& p);

// ---- the part (genfilter.cpp calls these) --------------------------------------------------------------------------------
void genmod_init();
bool genmod_handle(const char* kind, const Msg* m);  // "genmod"
void genmod_state(yyjson_mut_doc* d, yyjson_mut_val* generator);  // generator.modulation, generator.modulation_messages
void genmod_check();       // every quarter second: send again what the engine lacks
void genmod_engine_lost();
// A row's setting for a preset (false: none), and a preset's setting applied ("" or why not).
bool genmod_get(const std::string& slot, GmSetting* out);
std::string genmod_set(const std::string& slot, const GmSetting* s);  // null: off
int genmod_tasks();

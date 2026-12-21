// The generator part's own interface (a port of frontend/gateway.py's tones, sources, pass-through, input and output
// requests, and of the Generator page's rows and filters): the settings as plain structures, the pure functions that
// build the engine commands' arguments, and what other parts use (the sweeper, the impedance and calibration pages, the
// FRA, the offset measurement). Everything here runs with the lock held (gw.h).
#pragma once

#include <cstdint>
#include <string>
#include <utility>
#include <vector>

#include "arb_table.h"
#include "json.h"
#include "reply.h"

// The source slots (gateway.py, SOURCE_SLOTS) and the inputs' rows of the Generator page (interfaces.md, Section 25.5):
// the last source slots are kept for the pass-through of inputs 1 and 2, one each, and neither Add nor the offset
// measurement takes them.
constexpr int kGenSourceSlots = 8;
constexpr int kGenInputRows = 2;
constexpr int kGenInputSlot0 = kGenSourceSlots - kGenInputRows;  // source 6 (0-based) plays input 1, source 7 input 2

// A tone: tone 1 (the engine's tone 0, with the lock to an FFT bin) or tones 2 to 4 (the engine's tones 1 to 3, rows of
// the Generator page that the lock-in can reference and act on; interfaces.md, Section 8.5). NaN stands for a value the
// page left empty (Python's nan) and, in applied_dbfs, for None.
struct GenTone {
    bool on;
    double freq_hz;
    double requested_freq_hz;  // tone 1 only
    bool lock_fft_bin;         // tone 1 only
    int64_t fft_bin;           // tone 1 only; -1 for None
    double dbfs;
    int64_t channels;
    double applied_dbfs;
    GwReply message;  // tagged with the page whose request it answers (reply.h)
    double phase_deg;  // the phase at output frame 0 (interfaces.md, Section 8.6)
};

// A source slot's settings (gateway.py, _source_defaults). The pass-through (kind "pass": sub is the ring, 0 filtered,
// 1 raw) and the control outputs (kind "control": sub is the quantity, 0 X, 1 Y, 2 R, 3 phase, 4 the controller's
// value); Section 23. NaN in applied_db and info stands for None.
struct GenSource {
    std::string kind;
    int64_t sub;
    double freq, freq2, level_db, value, duty, phase_deg;
    int64_t seed, period, order;
    double length, fade_ms, repeat, ramp_ms;
    std::vector<std::pair<double, double>> tones;  // multitone: [frequency, level dB], at most 4
    std::string signal;  // multitone: the standard signal its tones came from (framework_plan.md, Section 123), or ""
    // square: the pulse's width, 0 for none, in output samples or microseconds; while set, the duty follows it at the
    // frequency (framework_plan.md, Section 126.7)
    double pulse_width = 0.0;
    std::string pulse_unit = "samples";  // "samples" or "us"
    int64_t channels;
    bool on;
    double gain_db;
    int64_t input, demod;
    double scale, offset;
    double burst_period, burst_on;
    double applied_db;
    double info;
    GwReply message;
    // Arbitrary waveform table (kind == "table", CMD_TABLE_LOAD = 46, SRK_TABLE = 13).
    std::string table_name;
    std::string table_format;
    std::string table_source;     // "upload", "folder", "text", "preset", or ""
    std::string table_rate_mode;  // "resample", "native", "refuse"
    int64_t table_channel;        // 0-based channel, or -1 for mono mix
    bool table_normalize;
    int64_t table_len;
    double table_source_rate;
    double table_play_rate;
    double table_peak;
    double table_raw_peak;
    double table_rms;
    double table_crest;
    bool table_resampled;
    std::string table_note;
    int64_t table_load_id;
    uint32_t table_engine_pid;
    std::vector<float> table_samples;
    ArbDecoded table_raw;
    // File playback (kind "stream", SRK_STREAM = 14; plan Section 48.2, interfaces.md Section 12.1): the row plays one
    // channel of a file. Rows that play together form a group led by one of them (stream_with: the leading row's slot,
    // -1 for a row that leads); the group plays as one engine source, its rows' channels starting in the same frame
    // and sharing the pause, the seek and the loop, each row on its own outputs with its own gain.
    std::string stream_file;       // the data folder's file name, or "upload:<n>" for a file the page sent
    std::string stream_label;      // the file's name as the page shows it
    std::string stream_channel;    // "1", "2", ... or "mix"
    int64_t stream_with;           // the slot of the row it plays with, -1: it leads
    std::string stream_rate_mode;  // "resample", "native" or "refuse" (the leading row's counts)
    bool stream_loop;              // the leading row's counts
};

// The pass-through's settings as the engine starts with them (interfaces.md, Section 23.2), and its status. NaN in the
// status numbers stands for None.
struct GenPass {
    double margin_ms, latency_ms, gain_limit_db;
    GwReply message;
    std::string state;
    double L, D, latency_now_ms;
    int64_t missing;
    double least, headroom_ms, headroom_min_ms, drift;
    bool delta_measured;
};

// ---- the settings, for other parts --------------------------------------------------------------------------------------
GenTone* gen_tone_data(int k);  // k = 0: tone 1; 1 to 3: tones 2 to 4
GenSource* gen_source_data(int k);
uint32_t gen_source_playing();
void gen_set_source_playing(uint32_t bits);
GenPass* gen_pass_data();
uint32_t gen_fra_outputs_mask();
void gen_set_fra_outputs_mask(uint32_t mask);

// What other parts answer for the generator, each registered by its part (null: none): whether the Sweeps page's sweep
// uses tone 0 or a source slot (scm_client sweeper.uses_tone0, uses_source; the sweeper part), the FRA's phase as last
// read (gateway.py, fra_phase; the FRA part) and the offset's source (delta["source"]; the lock-in part). Without them
// the generator takes no sweep, "idle" and "none".
void gen_set_sweep_hooks(bool (*uses_tone0)(), bool (*uses_source)(int k));
void gen_set_fra_phase_hook(const char* (*fra_phase)());
void gen_set_delta_source_hook(const char* (*delta_source)());
// Called after the generator sends a tone or source command (set, off or bursts), answered or not: the Generator page's
// preview asks for its phase trigger's reference again (interfaces.md, Section 8.10). Null: nobody is told.
void gen_set_output_command_hook(void (*sent)());
// Another part sent a command that changes what a row plays or its phase (the modulation, genmod.cpp): the hook
// above is called, as after a tone or source command, so that a phase trigger asks for its reference again.
void gen_output_command_notify();
bool gen_fra_playing();  // the FRA's excitation plays (aligning or measuring)
// Whether a Sweeps-page sweep borrows the row of filter slot `slot` ("tone0", "source2", ...): its modulation is then
// sent as off until the sweep ends (genmod.h; framework_plan.md, Section 100.11).
bool gen_sweep_holds(const std::string& slot);

// ---- page messages that other parts send too (gateway.py, _tone, _extra_tone, _source) ---------------------------------
void gen_tone_message(const Msg* m);        // tone 1
void gen_extra_tone_message(const Msg* m);  // tones 2 to 4 ("index" 1 to 3)
void gen_source_message(const Msg* m);

// ---- pure functions: the commands' arguments ---------------------------------------------------------------------------
struct GenCommandArgs {
    std::vector<double> args;
    std::vector<int64_t> iargs;
    std::string text;
};
// Code 40 for a source's settings (gateway.py, _source_command; interfaces.md, Section 5).
GenCommandArgs gen_source_command(const GenSource& s);
// Code 20 for a tone: frequency, peak amplitude 10^(dBFS/20), phase in radians; iargs the channel mask.
GenCommandArgs gen_tone_command(const GenTone& t);
// Code 44: margin and latency in seconds, the gain limit in dB.
GenCommandArgs gen_pass_command(const GenPass& p);
// processing.snap_to_fft_bin: the nearest interior FFT bin k fs / nfft (1 <= k <= nfft/2 - 1); bin -1 for none.
double gen_snap_to_fft_bin(double freq_hz, double fs, double nfft, int64_t* bin);

// ---- the FRA's view of the generator (gateway.py, _outputs_mask, _fra_shared, _fra_warning) ---------------------------
// A block's channel mask as the outputs it plays on, cut to the outputs the stream has: 0 is no output (a row that
// only modulates another, framework_plan.md Section 119), and a mask with bits above the stream's outputs, as
// 0xFFFFFFFF, every output there is (interfaces.md, Section 5).
uint32_t gen_outputs_mask(int64_t channels);
// Every output of the stream as a mask (all 32 bits without an output stream).
uint32_t gen_every_output();
// The outputs (1-based, rising) where a tone or a source that plays shares the mask, and what plays there.
std::vector<std::pair<int, std::vector<std::string>>> gen_fra_shared(uint32_t mask);
// A slot of gen_fra_shared by the Generator page's name for its row (ui_audit.md, GEN-23): "tone 1" is "the tone
// generator", "tone 2" to "tone 4" are "Tone 2" to "Tone 4", the inputs' pass-through slots are "input 1" and "input 2",
// and "source n" is "Source n"; anything else is returned as it is.
std::string gen_slot_label(const std::string& id);
// The note of other signals on a measurement's outputs, worded as the FRA page's note (interfaces.md, Section 8.5):
// "Output 1 also plays the tone generator: SAYS it." with outputs that carry the same signals in one clause
// ("Outputs 1 and 2 also play Source 5 and Tone 2"), clauses joined by "; " and "them" for more than one signal;
// empty when nothing is shared. SAYS is "the response contains" for the FRA and the sweeper.
std::string gen_shared_sentence(std::vector<std::pair<int, std::vector<std::string>>> shared, const std::string& says);
// The FRA's warning: gen_shared_sentence of gen_fra_shared(mask), saying "the response contains".
std::string gen_fra_warning(uint32_t mask);

// ---- between generator.cpp and genfilter.cpp ---------------------------------------------------------------------------
// The rows' actions on tone and source slots (gateway.py, _extra_tone and _source called with a dictionary).
void gen_extra_tone_set(int k, bool has_on, bool on);
void gen_source_set_on(int k, bool on);
bool gen_engine_present();
// A page request the gateway did not understand (gateway.py, ws_handler): the shared header shows it on every page.
void gen_not_understood(const char* kind, const char* error_type, const std::string& text);
// Python's int() of a JSON value: false with the error's type and text for a value int() refuses.
bool gen_py_int(yyjson_val* v, int64_t* out, std::string* err_type, std::string* err_text);
std::string gen_py_repr(yyjson_val* v);

// A table loaded into source slot `slot` (0 to 5) without an HTTP request, as the table route does (a preset's tables;
// framework_plan.md, Section 86.12): mode "preset" with a built-in preset's name, or "folder" with a file of the data
// folder (its channel for a WAV or a recording), at rate_mode "resample", "native" or "refuse". Called without the
// gateway's lock, which it takes itself. Returns "" when loaded, else why not; *warning gets the route's warning.
std::string gen_table_load(int slot, const std::string& mode, const std::string& what, int channel,
                           const std::string& rate_mode, bool normalize, std::string* warning);

// File playback's second row (genfilter.cpp): a source slot no row shows (-1: none), and a row shown for one.
int genfilter_free_source_slot();
void genfilter_show_source_row(int k);

// The generator filters' state, for the rows (genfilter.cpp).
bool genfilter_slot_filtered(const std::string& slot);
bool genfilter_has_bits();
uint32_t genfilter_bits();
void genfilter_set_bits(bool known, uint32_t bits);  // the status of code 43, read by gen_poll

// For checks: the messages the rows and the previews sent to pages (generator_rows_reply, genfilter_view), recorded
// while on, and the number of generator filter tasks still running (previews, loads again).
void genfilter_record_sends(bool on);
std::vector<std::string> genfilter_take_sent();
int genfilter_tasks();
int gen_tasks();  // the generator's polls still running

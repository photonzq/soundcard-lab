// The Generator page's preview of the output (notes/framework/interfaces.md, Section 8.1): the output monitor, a port
// of frontend/scm_client/monitor.py (OutputMonitor), and what other parts read of the preview part (preview.cpp): the
// settings (gateway.py, self.prev_cfg) and the monitor while it is open (self.outmon), which the Files page saves.
//
// The engine writes every block it renders into the output stream's ring after the sources are summed and held within
// the level limit, and the same block then goes to the device (engine/src/output.cpp, output_render). Reading that ring
// shows what the device is given, with the sum and the limit, rather than what the settings ask for. The ring is read
// without the engine waiting (interfaces.md, Section 2), so a slow reader only misses frames; the scope and the spectrum
// start again at a break, as for the input.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "engine_link.h"
#include "json.h"
#include "processing.h"
#include "stream_reader.h"

// The waveform measurements use the newest half second of output (monitor.py, MEASURE_SECONDS). The half second is a
// design choice of monitor.py.
constexpr double kMonitorMeasureSeconds = 0.5;

// The preview's settings as the monitor takes them (gateway.py, prev_cfg; interfaces.md, Section 8, message
// `preview`): span (s, up to 10), trigger ("auto": a rising edge through `level` on output `channel`, free-running after
// a third of a second without one; "generator": the phase of a tone, a source or a row's own modulator, Section 8.10;
// "free": the newest span), channel, level (FS), nfft, window (a name of WINDOWS), average (0: the latest FFT frame;
// N > 0: exponential average with a time constant of N frames), pixels, and for "generator" gen_ref ("tone", "source"
// or "mod"), gen_number (0 to 3 for a tone, 0 to 7 for a source slot, and for a modulator its row, 0 to 11: tones 0 to 3,
// then sources 0 to 7), gen_part (a modulator's part: 0 the amplitude part, 1 the angle part; interfaces.md, Section
// 42) and gen_phase_deg (the trigger phase, 0 to 360 degrees). With "generator", channel and level are the fallback's.
// The ranges are interfaces.md's (Section 8, message `preview`); the defaults are preview.cpp's preview_cfg.
struct PreviewCfg {
    double span;
    std::string trigger;
    double channel;
    double level;
    double nfft;
    std::string window;
    double average;
    double pixels;
    std::string gen_ref;
    double gen_number;
    double gen_part;
    double gen_phase_deg;
};

// A tone's, source's or modulator's phase reference as code 77 gives it (interfaces.md, Sections 8.10 and 42.2): the
// phase phase0 (1/2^64 of a cycle) holds at output frame index0 and advances by step per frame.
struct PreviewPhaseRef {
    uint64_t index0, phase0, step;
};

// The output monitor (monitor.py, OutputMonitor): a scope trace, an averaged spectrum and readout measurements of the
// frames the engine gives its output device.
struct OutputMonitor {
    StreamMap* stream;  // owned: closed by monitor_close
    double rate;
    uint32_t channels;
    StreamReader reader;  // at most one second per poll
    bool reader_on;
    Scope scope;
    Spectrum spectrum;
    // What was sent last: the scope's trace by its number (Python compares the trace objects), the spectrum by its
    // version and total.
    bool has_sent_scope;
    uint64_t sent_scope_id;
    bool has_sent_spec;
    uint64_t sent_spec_version;
    int64_t sent_spec_total;
    bool fresh;  // frames arrived or the settings changed since the last trace
};

// The monitor of an opened stream mapping (it takes the mapping over); false if the reader's buffers cannot be had, the
// mapping then closed.
bool monitor_open(OutputMonitor* mon, StreamMap* stream);
void monitor_close(OutputMonitor* mon);
// The settings (monitor.py, configure). Segments overlap by half. With the trigger "generator" and a reference, the
// scope triggers on the reference's phase gen_phase_deg; with "generator" and no reference (null), on the level, as
// "auto" (the fallback). The overlap of a half is interfaces.md's ("FFT frames overlap by half", Section 8), a design
// choice.
void monitor_configure(OutputMonitor* mon, const PreviewCfg& cfg, const PreviewPhaseRef* ref = nullptr);
// The trigger phase in 1/2^64 of a cycle: gen_phase_deg / 360 of a cycle, rounded, 360 degrees being 0. (2^64 units
// are the engine's full cycle of a 64-bit phase accumulator: interfaces.md, Section 8.10.)
uint64_t preview_phase_units(double deg);
// The frames since the last poll, up to four seconds of them (catching up if more than a second is waiting).
// (Four reads of at most one second each, the reader's buffer: a design choice of monitor.py.)
void monitor_poll(OutputMonitor* mon);
// A trace not sent yet, or null. Without new frames there is no new trace.
const RefScopeTrace* monitor_scope_trace(OutputMonitor* mon, uint32_t pixels);
// dBFS rows (channels x bins, float32) of a spectrum not sent yet; false if there is none.
bool monitor_spectrum_rows(OutputMonitor* mon, std::vector<float>* db, uint32_t* rows);
// Send the newest trace and spectrum again (to a page that has just asked for them).
void monitor_resend(OutputMonitor* mon);
// The readout's fields added to out (monitor.py, readout): channels (per output channel the waveform measurements of
// measure.h over the newest kMonitorMeasureSeconds, peak, the largest magnitude, and the largest tone above 10 Hz of
// the spectrum, tone_hz and tone_dbfs), seconds, triggered, segments, missed_frames, bin_hz, enbw_bins.
// (The 10 Hz below which no tone is sought is monitor.py's, processing.py's skip_hz default, a design choice.)
void monitor_readout(OutputMonitor* mon, yyjson_mut_doc* d, yyjson_mut_val* out);

// ---- the preview part (preview.cpp) -----------------------------------------------------------------------------------

// The preview's settings: the store's object "preview" (gateway.py, prev_cfg). Not to be kept across gw_cmd, gw_sleep
// or the end of the caller's function (json.h).
yyjson_mut_val* preview_settings();
PreviewCfg preview_cfg();
// The output monitor while it is open, else null (gateway.py, self.outmon).
OutputMonitor* preview_monitor();
// Open the monitor on the stream mapping `name` of generation `generation` and configure it with the settings, as
// preview_check does when a page shows the preview and the output slot names a new mapping; false if the mapping
// cannot be opened (it is being opened: tried again at the next check).
bool preview_open(const char* name, uint32_t generation);
// The "out_readout" text message (gateway.py, _out_readout).
std::string preview_readout_text();
// The generator part sent a tone or source command (wiring.cpp connects it): with a phase trigger chosen, the preview
// asks for the phase reference again (interfaces.md, Section 8.10).
void preview_generator_command();
// The phase-reference requests still running (tasks of their own), for checks that wait for them.
int preview_tasks();

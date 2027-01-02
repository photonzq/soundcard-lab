// The parts of the gateway, each a port of a part of frontend/gateway.py or of a service of frontend/scm_client, and
// the functions the core calls in the order the Python gateway's main loop and handlers call them. Each part keeps its
// own state in its file (or in the store, json.h) and adds its fields to the state message itself. Every function runs
// with the lock held (gw.h); a part that waits for the engine does it through gw_cmd.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "json.h"

struct MeasCorrelation;  // measure.h
struct Result;           // engine_link.h

// ---- the main page: scope, persistence, spectrum, spectrogram, measurements (main_page.cpp) ----------------------------
void main_init();
void main_stream_attached();  // a new input stream: the spectrogram's rate and channels, the tone's FFT bin
void main_stream_closed();
void main_results_closed();
void main_set_persist_rate(double rate);  // --persist-rate: pictures per second at most, 0.5 to 100 (code 39)
void main_engine_setup();  // a results mapping just found: the offset, the scope, the persistence, the spectrum
void main_read();          // the frames since the last pass: the spectrogram
void main_send_traces();   // the engine's newest trace, spectrum and persistence picture, and spectrogram rows
std::string main_readout();
// The Meters trend's log's readout, from the engine's newest results read into the log's own copies, and the readout
// due every 0.2 s: the pages', and the log's from the pages' copies when traces_taken (send_engine_traces ran in this
// pass) or else from its own; it returns the readout given to the log, empty for none (framework_plan.md, Section 131).
std::string main_log_readout();
std::string main_readout_due(bool traces_taken);
// The readout of the copies the trace CSVs read (main_files_spectrum_result; framework_plan.md, Section 135.3).
std::string main_files_readout();
bool main_handle(const char* kind, const Msg* m);
void main_state(yyjson_mut_doc* d, yyjson_mut_val* m);
void main_page_opened(int page);
void main_views_added(int page, unsigned added);
double main_spectrum_nfft();
void main_set_delta_value(double frames);  // the scope's copy of the offset (Section 8)

// ---- the generator: tones, sources, rows, pass-through, input and output streams (generator.cpp) ---------------------
void gen_init();
void gen_route_init();
bool gen_handle(const char* kind, const Msg* m);
void gen_state(yyjson_mut_doc* d, yyjson_mut_val* m);
void gen_poll();          // once a second while there is an output stream: which sources play, the pass-through
void gen_check();         // every quarter second: the generator filters' output (genfilter)
void gen_engine_lost();   // nothing plays any more
void gen_output_lost();   // the output's device lost: nothing plays, those that did say why
void gen_engine_setup();  // the pass-through's settings, if a page changed them
void gen_stop_output();   // the Stop button (POST /stop): everything is off
void gen_shutdown();      // the gateway stops: tones and sources off
void gen_resolve_tone_freq();
void gen_tone_nfft_changed();  // the spectrum's FFT length changed: a tone locked to a bin moves with it
bool gen_slot_plays(const char* slot);
bool gen_tone_on();
int gen_fra_outputs();

// ---- the output preview of the Generator page (preview.cpp) -------------------------------------------------------------
void preview_init();
bool preview_handle(const char* kind, const Msg* m);
void preview_check();  // open or close the output monitor as pages show the preview
void preview_tick(double t);
void preview_state(yyjson_mut_doc* d, yyjson_mut_val* m);
void preview_engine_lost();

// ---- the lock-in, the offset and feedback (lockin.cpp) -------------------------------------------------------------------
void lockin_init();
bool lockin_handle(const char* kind, const Msg* m);  // lockin, delta
void lockin_tick(double t);                            // the snapshot and the lock-in stream, also without a page
void lockin_state(yyjson_mut_doc* d, yyjson_mut_val* m);
void lockin_results_closed();
void lockin_stream_attached();
void lockin_set_delta(double frames, const char* source);  // the one offset (Section 8): "hand", ...

// ---- the zoom spectrum (zoom.cpp; interfaces.md, Section 40) --------------------------------------------------------------
void zoom_init();
bool zoom_handle(const char* kind, const Msg* m);  // zoom
void zoom_engine_setup();   // a results mapping just found: the zoom as set, again
void zoom_results_closed();
void zoom_tick();           // the engine's newest zoom result to the pages, each pass
void zoom_views_added(int page, unsigned added);
void zoom_state(yyjson_mut_doc* d, yyjson_mut_val* m);
// Whether a single acquisition that the page started is still under way: the REST front end's wait (framework_plan.md,
// Section 50.11).
bool zoom_run_going(int page);

// ---- the correlation page and the active channels (correlation.cpp; interfaces.md, Section 41) -------------------------
void correlation_init();
bool correlation_handle(const char* kind, const Msg* m);  // correlation, active_channels
void correlation_engine_setup();   // a results mapping just found: the entries as set, again
void correlation_results_closed();
void correlation_tick();           // the entries again on a change of the streams; the newest rows to the pages
void correlation_state(yyjson_mut_doc* d, yyjson_mut_val* m);
// The newest result while entries run, for the Files page's and the REST front end's trace "correlation" (files.cpp).
bool correlation_latest(const Result** r);
// A row's automatic peak (framework_plan.md, Section 145.8): a pair's of largest magnitude within the search limit, an
// autocorrelation's largest value past its first zero crossing after lag 0.
MeasCorrelation correlation_row_peak(const float* r, uint32_t lags, uint32_t center, double fs, uint32_t nfft,
                                     uint32_t estimator, bool autoc);
// For a preset (preset.cpp): the settings as stored (null when none) and merged from a preset's section; the active
// list of the device open in a direction, and set from a preset's.
yyjson_mut_val* correlation_settings_value();
void correlation_load_settings(yyjson_val* src, std::vector<std::string>* refused);
std::vector<int64_t> correlation_active(bool input);
bool correlation_load_active(bool input, yyjson_val* channels);
// The table of active channels kept on the host (framework_plan.md, Section 185.17): on, the gateway's own program
// (main.cpp) takes the data folder's settings/active_channels.json at start and writes it at each change; off, as for
// the check programs, neither. A check names a file of its own instead of the data folder's (empty: the data folder's).
void correlation_keep_table(bool on);
void correlation_set_table_file_for_check(const std::string& file);

// ---- the frequency response (fra.cpp) -------------------------------------------------------------------------------------
void fra_init();
bool fra_handle(const char* kind, const Msg* m);
void fra_tick(double t);  // the status while a page shows the FRA or the impedance
void fra_state(yyjson_mut_doc* d, yyjson_mut_val* m);
void fra_results_closed();
void fra_views_added(int page, unsigned added);
void fra_stop_output();
// Whether a run or an alignment that the page started (its `fra` `start` or `align`) has not reached an end state yet
// (framework_plan.md, Section 50.9): the REST front end's wait. False without the engine's FRA.
bool fra_run_going(int page);
bool fra_route_init();  // /fra/impulse/{run}

// ---- the histogram of the samples, on the Meters page (histogram.cpp; interfaces.md, Section 29) ------------------------
bool histogram_handle(const char* kind, const Msg* m);
void histogram_tick(double t);         // the input's frames since the last pass, while a page shows the histogram
void histogram_stream_attached();      // a new input stream: counted from the start again
void histogram_stream_closed();        // before the stream is closed: the reader goes
void histogram_state(yyjson_mut_doc* d, yyjson_mut_val* m);

// ---- the meters and their harmonics (meters.cpp) --------------------------------------------------------------------------
void meters_init();
bool meters_handle(const char* kind, const Msg* m);
void meters_check();
void meters_tick(double t);
void meters_state(yyjson_mut_doc* d, yyjson_mut_val* m);
void meters_engine_setup();
void meters_shutdown();
// The Meters trend's log on disk (meters_log.h; plan Section 55): on in the gateway program, off in the checks; fed
// by each readout built for the pages; a closed page's traces leave it, except the last page's while saving (Section
// 56.4); the log itself for the Files part's CSV.
struct MetersLog;
void meters_log_enable(bool on);
void meters_log_readout(const std::string& readout);
void meters_log_page_closed(int page);
// Whether saving the Meters trend's log needs the messages of `source` ("meters" or "readout"), with or without a
// page (framework_plan.md, Section 56.4; meters_log.h, mlog_wants).
bool meters_log_wants(const char* source);
MetersLog* meters_log();

// ---- the input filter (input_filter.cpp) ----------------------------------------------------------------------------------
void filter_init();
bool filter_handle(const char* kind, const Msg* m);
void filter_tick(double t);  // the engine's filter slot
void filter_state(yyjson_mut_doc* d, yyjson_mut_val* m);
void filter_stream_attached(double rate);
void filter_engine_setup();
void filter_results_closed();  // a new mapping counts its results from 0
bool filter_has_name();  // the engine has a filtered stream

// ---- the input's controls: gains, kinds, microphones, channel mapping (input_controls.cpp) -------------------------------
void incontrols_init();
bool incontrols_handle(const char* kind, const Msg* m);  // input_controls
void incontrols_check();  // every quarter second: the mapping named in the state record, opened and copied
void incontrols_state(yyjson_mut_doc* d, yyjson_mut_val* m);
void incontrols_engine_lost();

// ---- the generator filters and the rows (genfilter.cpp) -------------------------------------------------------------------
void genfilter_init();
bool genfilter_handle(const char* kind, const Msg* m);  // genfilter, generator_rows
void genfilter_check();
void genfilter_state(yyjson_mut_doc* d, yyjson_mut_val* m);
void genfilter_engine_lost();

// ---- the sweeper (sweeper.cpp) --------------------------------------------------------------------------------------------
void sweep_init();
bool sweep_handle(const char* kind, const Msg* m);
void sweep_state(yyjson_mut_doc* d, yyjson_mut_val* m);
void sweep_stop(const char* why);
void sweep_views_added(int page, unsigned added);
bool sweep_run_going(int page);  // a sweep that the page started still runs (framework_plan.md, Section 50.9)

// ---- the impedance page (impedance.cpp) -----------------------------------------------------------------------------------
void impedance_init();
bool impedance_handle(const char* kind, const Msg* m);
void impedance_state(yyjson_mut_doc* d, yyjson_mut_val* m);
void impedance_views_added(int page, unsigned added);
bool impedance_run_going(int page);  // a sweep that the page started still measures (framework_plan.md, Section 50.9)

// ---- the calibration (calibration.cpp) ------------------------------------------------------------------------------------
void calibration_init();
bool calibration_handle(const char* kind, const Msg* m);
void calibration_state(yyjson_mut_doc* d, yyjson_mut_val* m);
void calibration_views_added(int page, unsigned added);
bool calibration_needs_reload();

// ---- the Files page and the recorder (files.cpp, record.cpp) --------------------------------------------------------------
void files_init();
bool files_handle(const char* kind, const Msg* m);
void files_state(yyjson_mut_doc* d, yyjson_mut_val* m);
// whether the traces offered (files.available) changed since the last call; the loop then sends the state
bool files_available_changed();
void files_lockin_history_state(yyjson_mut_doc* d, yyjson_mut_val* lockin);
void record_init();
bool record_handle(const char* kind, const Msg* m);
// Whether a recording that the page started is still starting, or an export that its request started (or the end of a
// recording it started) still runs (framework_plan.md, Section 50.9). The recording itself is not waited for: it runs
// until it is stopped or its length ends.
bool record_run_going(int page);
void record_tick(double t);
void record_state(yyjson_mut_doc* d, yyjson_mut_val* m);
std::string record_folder();  // the data folder, which is the recorder's (Files page, impedance and calibration sets)

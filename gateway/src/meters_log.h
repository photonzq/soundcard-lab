// The Meters page's trend log, kept by the gateway on disk (framework_plan.md, Section 55; interfaces.md, Section
// 19.5): the values of the trend's traces, as the pages name them, up to 1000 hours, 10 by default, in segment files of
// a folder `meters_log` in the data folder, so that the log neither lives in a browser tab nor takes the gateway's
// memory, and Save CSV streams it from the files.
//
// Each page that shows the trend sends its traces ({type: "meters", log_traces}); the gateway logs the union of the
// traces of the pages open. Each new meters interval and each new readout that the gateway sends to the pages gives
// every trace it feeds one value, taken from the same message by the page's rules (meters.js, valueFs): a reading of
// the meters slot, a sound level, a reading of the harmonic fit (interfaces.md, Section 26.6) or a measurement of the
// readout, an rms or peak in dBFS as 20 log10 of it (times sqrt 2 for an rms), the crest factor in dB as 20 log10 of
// it, NaN where there is none. The bank runs while a page shows the meters (interfaces.md, Section 19.3), and while
// saving needs it: the traces of the last page that closes while saving stay, held under kMlogHeldPage, until a page
// sends its traces again or saving stops, and the gateway keeps the bank and the readout going for them
// (framework_plan.md, Section 56.4), and the harmonic fit when one of them takes its readings.
//
// The values are gathered in memory and written every 10 s (or a tenth of the length kept) as records of 24 bytes:
// the time (seconds since 1970, UTC, as a double), the value in full-scale terms (a double) and the trace's number (a
// 32-bit integer, then 4 bytes of padding). A segment spans at most an hour, or a tenth of the length kept; whole
// segments older than the length kept are deleted. A change of the data folder and Clear start the log again; files
// of an earlier run are deleted when the log is first used.
//
// Every function is called with the gateway's lock (G->mu) held, except mlog_write_csv, which reads the files of a
// view taken under the lock; while a view is out, deletions wait until mlog_release.
#pragma once

#include <cstdint>
#include <cstdio>
#include <functional>
#include <map>
#include <string>
#include <vector>

// A trace as a page names it (meters.js: reading, channel, unit, weighting and time of a sound level, a Note's source,
// reference and gate, a frequency's machine in RPM), with the page's key and title and the unit its CSV writes.
struct MlogTrace {
    std::string key;      // the page's identity of the trace: reading, channel, unit, weighting and time, and a Note's
                          // or RPM's settings
    std::string reading;  // rms, ac_rms, mean, peak, pkpk, max, min, crest, level, peak_hold, peak_freq, freq, note,
                          // thd, thdn, snr; the harmonic fit's thd_fit, h2_fit to h5_fit, fund_fit, phase_fit
    // (a fit reading's unit: thd_fit % or dB, h2_fit to h5_fit dBc, fund_fit dBFS, phase_fit °)
    int ch = 0;
    std::string unit;     // the unit the value is kept in: dBFS, FS, ratio, dB, Hz, %; a frequency's samples, s or RPM;
                          // a Note's note (the MIDI number) or cents (framework_plan.md, Section 93.9)
    std::string weighting = "a", time = "f";  // a sound level's
    // A Note's: its source, "peak" (the spectrum's fundamental, f1_hz) or "crossings" (the waveform's freq_hz), its
    // reference A4 in Hz, and its gate, the spectrum's fundamental level (level_dbfs) in dBFS below which it gives none.
    std::string source = "peak";
    double ref = 440.0, gate = -60.0;
    // A frequency's in RPM: the machine, "events", "two" or "four" (stroke), and its count of events or cylinders.
    std::string kind = "events";
    double count = 1.0;
    std::string title;     // as the page's CSV names it
    std::string csv_unit;  // the unit as the page's CSV names it where it differs from unit: a Note's, RPM's
};

struct MlogRecord {
    double t;       // seconds since 1970, UTC
    double v;       // the value in full-scale terms; NaN for none
    uint32_t id;    // the trace's number in MetersLog::traces
    uint32_t pad;
};
static_assert(sizeof(MlogRecord) == 24);

struct MlogSegment {
    std::string path;
    double first = 0.0, last = 0.0;  // the times of its first and last record
    uint64_t records = 0;
    uint64_t bytes = 0;
};

// The calibration in force for the log's values (framework_plan.md, Section 138): its name, each input's factor K in
// V/FS and full-scale level in dB SPL (NaN where the file has none), and the input volume's warning (empty while the
// volume agrees with the calibration's), from the time of its first value on.
struct MlogCalInput {
    int ch = 0;
    double k_v_per_fs = 0.0, fs_spl_db = 0.0;
};
struct MlogCalibration {
    double t = 0.0;
    std::string name, volume_warning;
    std::vector<MlogCalInput> inputs;
};

struct MetersLog {
    bool enabled = false;      // off in the check programs unless they switch it on
    bool recording = false;    // the page's Start saving / Stop saving, off at the start (plan Section 56)
    std::string dir;           // the folder of the segments; empty until the first values
    double seconds = 36000.0;  // the length kept
    std::vector<MlogTrace> traces;            // every trace logged since the gateway started, by number
    std::map<int, std::vector<std::string>> page_keys;  // the trend's traces of each page, by key
    std::vector<MlogSegment> segs;
    std::FILE* cur = nullptr;
    uint64_t next_file = 1;
    std::vector<MlogRecord> pend;  // gathered, not yet written
    bool has_last = false;
    double last = 0.0;             // the time of the newest record
    int readers = 0;
    std::vector<std::string> doomed;
    std::string error;
    double error_t = 0.0;  // with an error: the time of the first value not written (Unix seconds)
    // The calibrations of the values kept, oldest first: one is added at the first value logged under a calibration
    // other than the newest's; the newest at or before the oldest value kept stays (Section 138). Like the trace
    // table they are held in memory, as the log itself is readable only while the gateway runs.
    std::vector<MlogCalibration> cals;
    MlogCalibration cal_now;  // the calibration in force, as mlog_set_calibration gave it last
};

// A view of the log for one CSV.
struct MlogView {
    std::vector<std::string> paths;
    std::vector<uint64_t> bytes;
    double cutoff = 0.0;              // records before this time are older than the length kept
    std::vector<MlogTrace> traces;    // a copy of the table, by number
    std::vector<MlogCalibration> cals;  // a copy of the calibrations of the values
};

// The calibration in force now (the gateway's, as the pages convert with it): the next values logged are recorded
// under it.
void mlog_set_calibration(MetersLog* h, const MlogCalibration& c);

// The traces of one page's trend (each with key, reading, ch, unit, weighting, time and title); an empty list for a
// page that shows none or closed.
void mlog_set_page_traces(MetersLog* h, int page, const std::vector<MlogTrace>& traces);
// A page closed: its traces leave the union, except those of the last page with trend traces while saving, which stay
// under kMlogHeldPage (Section 56.4).
void mlog_page_closed(MetersLog* h, int page);
constexpr int kMlogHeldPage = -1;  // the page number of the traces held for a closed page; no page has it
// Whether saving needs the messages of `source` ("meters": the meters messages; "readout": the readouts): saving is on
// and a trace logged now (a page's, or held) takes its values from them (Section 56.4).
bool mlog_wants(const MetersLog* h, const char* source);
// Whether saving needs the engine's harmonic fit: saving is on and a trace logged now takes one of its readings
// (thd_fit, h2_fit to h5_fit, fund_fit, phase_fit; interfaces.md, Section 26.6), so that the gateway keeps the fit on.
bool mlog_wants_harmonics(const MetersLog* h);
// The number of traces logged now (the union of the pages').
size_t mlog_traces_now(const MetersLog* h);
void mlog_set_seconds(MetersLog* h, double seconds);
// One message the pages get, at time t (seconds since 1970): source "meters" (a meters interval) or "readout"; every
// trace it feeds gets a value. folder is the data folder.
void mlog_sample(MetersLog* h, const std::string& folder, const char* source, const std::string& message, double t);
// The value of a trace from a message of its source, by the page's rules (meters.js, valueFs); NaN for none. For checks
// and for mlog_sample.
double mlog_value(const MlogTrace& tr, const char* source, const std::string& message, bool* fed);
void mlog_clear(MetersLog* h);
// Start or stop saving (plan Section 56): stopping writes the records gathered and keeps the files for Save CSV;
// starting again appends to them, a gap in the times where nothing was saved.
void mlog_set_recording(MetersLog* h, bool on);
// The records within the length kept (gathered ones included) and the bytes on disk.
uint64_t mlog_records(const MetersLog* h);
uint64_t mlog_bytes(const MetersLog* h);
bool mlog_view(MetersLog* h, MlogView* v);
void mlog_release(MetersLog* h);
// The CSV of a view, as the Meters page's Save CSV wrote it (meters.js, trendCsv): the header, then a row per value in
// time order: the time in UTC, the seconds from the first value, the trace's title, the value and its unit. With a
// system of physical units ("dbv", "dbu" or "spl", the page's choice), each value converted by the page's rules with
// the calibration in force when it was logged (Section 138) and three more columns: the value in full-scale terms,
// its unit and `calibration`, that calibration as the page describes one. False if a file could not be read or
// the sink refused. Before the header,
// the time lines of interfaces.md, Section 37: `written` (Unix seconds) and, when the view holds a value, the time zero
// of the seconds column, its first value's time.
bool mlog_write_csv(const MlogView& v, const std::string& system, double written,
                    const std::function<bool(const std::string&)>& sink);
// A number as JavaScript's String(x) writes it (the shortest digits that read back, ECMAScript Number::toString).
std::string mlog_js_number(double x);

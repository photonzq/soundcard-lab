// Presets (notes/framework/framework_plan.md, Sections 86.8 to 86.16; interfaces.md, Section 36): the settings that
// decide what is measured, saved as a JSON file of their own and loaded back, for one section or for all.
//
// A saved preset holds the sections of Table 200 but `paths`: the audio interface by name, the input's controls and
// filter, the Generator, the scope, the spectrum with its views, the spectrogram, the measurements, the lock-in, the
// meters with their layout and the histogram, the FRA, the sweeps and the impedance. Numbers count from 1, outputs are
// lists, a source's variant is named. A load sends each section's settings as the messages a page sends, through the
// core (gw_handle) as the asking page's request, in the order of Section 86.12, after checking each item against the
// streams in force; an item that fails a check or is refused is skipped, the load goes on, and the report names it.
#pragma once

#include <string>
#include <vector>

#include "json.h"

// One line of a load's report: the section's label ("Lock-in"), what happened ("set", "skipped" or "note"), the words.
struct PresetLine {
    std::string section, kind, text;
};

// The current settings as a preset's text (pretty JSON): every section the gateway holds settings for, none of paths.
std::string preset_text(const std::string& name, const std::string& note);

struct PresetLoad {
    std::vector<std::string> sections;  // the keys to load; empty: every section the preset holds
    bool start_outputs = true;          // the Generator's tones and sources that the preset has on start
    int page = 0;                       // the asking page, whose request each message is
    std::string name;                   // for the report and the console
};

// Loads a preset (its root object) as PresetLoad says and returns the report. Runs with the gateway's lock held (as a
// task does) and releases it where it waits: for a stream reopened, an engine command, a table prepared.
std::vector<PresetLine> preset_load(yyjson_val* preset, const PresetLoad& how);

// The match of a device's name among the names listed: the exact name, then the name without the instance number
// Windows puts into a USB device's name ("Analog 1/2 (3- E2x2)" as "Analog 1/2 (E2x2)"), then, for a name holding
// ? or *, the first name the pattern matches without regard to case. The index, or -1; *how says which, and *others
// lists the other names a pattern matched.
int preset_match_device(const std::string& want, const std::vector<std::string>& names, std::string* how,
                        std::vector<std::string>* others);

// The file's name for a saved preset: letters, digits, spaces, dots, hyphens and underscores, at most 80 characters,
// without ".json"; "" when nothing of the name is left.
std::string preset_file_name(const std::string& name);

// A preset file's text read as JSON, strictly (no comments, no trailing commas), a leading UTF-8 byte-order mark
// passed over (notes/framework/preset_file_format.md); null when it is not JSON. The caller frees the document.
yyjson_doc* preset_parse(const std::string& text);

// The part's functions (modules.h): the routes, the page message "preset" (save, delete, load) and the state's
// field "presets" (the last reply, whether a load runs and its step).
void preset_init();
bool preset_handle(const char* kind, const Msg* m);
void preset_state(yyjson_mut_doc* d, yyjson_mut_val* m);
// Whether a preset's load that the page asked for still runs (framework_plan.md, Section 50.9).
bool preset_run_going(int page);
// Whether any preset's load runs, whoever asked for it.
bool preset_loading();

// The interface the user picked last in the Settings dialog (framework_plan.md, Section 185.13), kept in the data
// folder as settings/last_interface.json, a preset whose only section is the audio interface, its active channels
// left out. preset_pick_save, after a pick the engine did: once the streams run (in a task, at most 10 s), the file
// is written. preset_pick_reopen, when an engine chose its devices by the rating at its start: the kept interface is
// reopened where it is present, as a preset's step does, and the rating's choice stays where it is not.
// preset_pick_busy while that reopening runs (its reopenings are no picks); preset_pick_status says what it did.
void preset_pick_save();
void preset_pick_reopen();
// On in the gateway's own program only (main.cpp; framework_plan.md, Section 185.17), so that no check program reads
// or writes the data folder's file: off, preset_pick_save and preset_pick_reopen do nothing.
void preset_pick_enable(bool on);
bool preset_pick_busy();
std::string preset_pick_status();

"""The Generator page names the row a sweep of the Sweeps page holds, as the user asked ("clearly labeled when sweeper
under use"), and a sweep of two tones no longer takes the Input 2 row (the user's choice: a free source slot).

A sweep of one tone plays on the tone generator, as before. A sweep of two tones plays on the first of Source 1 to 6
(engine sources 0 to 5) that is neither switched on nor playing, chosen at its start, and is refused when all six
play; the inputs' rows (engine sources 6 and 7) are never taken. While a sweep runs, the row it holds is shown as
"Sweep stimulus" (also when it was not added to the page): a Sweeps page button, its On box and crossings disabled,
the sweep's outputs, no remove button, a dashed border, and its lines the stimulus at the step measured and the step
count; the block's tooltip names the slot.

The gateway's state record `sweep` gains `stimulus`, `outputs`, `level_dbfs` and `freq_hz` (null when no sweep runs)
and is sent again at each step; the sweeper asks the generator which sources are busy (a new hook). Changes
gateway/src/sweep_calc.h, sweeper.h, sweeper.cpp and wiring.cpp; gateway/checks/sweep_check.cpp and its reference data
(gateway/checks/data/sweep_calc.json); frontend/web/generator.js, generator.css and sweeps.html; frontend/checks/
generator_page_check.js; notes/framework/interfaces.md (Sections 8.1 and 26.3) and the archive index.
In each file the tokens are renamed first; then each old text must occur once (the reference data's as counted);
files keep their line ends; a part whose new text is already there is skipped.
Run from the repository root:  python sweep_row_label.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"

SWEEP_CALC_H = [
    ("constexpr int kSweepTwinSource = 7;  // engine source number 7 (the Generator page's eighth source slot) plays the twin tone\n",
     "constexpr int kSweepTwinSlots = 6;  // two tones play on the first free one of engine sources 0 to 5 (Source 1 to 6);\n"
     "                                    // 6 and 7 are the inputs' rows and are never taken\n"),
]

SWEEPER_H = [
    ("// Optional richer generator integration (wired once the generator part is present): shared-output warning, tone 0 and\n"
     "// engine source k (kSweepTwinSource) save/restore and \"in use by the sweep\" message. When absent, tone 0 falls back\n"
     "// to the store's \"tone\" object and source 7 restores via CMD_SOURCE_OFF + source_stopped_hook.\n",
     "// Optional richer generator integration (wired once the generator part is present): shared-output warning, tone 0 and\n"
     "// the two tones' engine source k save/restore, \"in use by the sweep\" message, and which sources are busy. When\n"
     "// absent, tone 0 falls back to the store's \"tone\" object, the source restores via CMD_SOURCE_OFF +\n"
     "// source_stopped_hook, and every source counts as free.\n"),
    ("    void (*set_source_message)(int k, const char* msg);\n};\n",
     "    void (*set_source_message)(int k, const char* msg);\n"
     "    // engine source k is switched on or plays: a sweep of two tones takes the first of 0 to 5 that is not\n"
     "    bool (*source_busy)(int k);\n};\n"),
]

WIRING = [
    ("static void sweep_set_source_message(int k, const char* msg) {\n"
     "    if (GenSource* s = gen_source_data(k)) s->message = msg ? msg : \"\";\n}\n",
     "static void sweep_set_source_message(int k, const char* msg) {\n"
     "    if (GenSource* s = gen_source_data(k)) s->message = msg ? msg : \"\";\n}\n"
     "\n"
     "// A sweep of two tones takes the first of engine sources 0 to 5 that is neither switched on nor playing\n"
     "// (interfaces.md, Section 26.3).\n"
     "static bool sweep_source_busy(int k) {\n"
     "    const GenSource* s = gen_source_data(k);\n"
     "    return ((gen_source_playing() >> k) & 1u) != 0 || (s != nullptr && s->on);\n}\n"),
    ("        sweep_save_source, sweep_restore_source, sweep_set_source_message,\n    };\n",
     "        sweep_save_source, sweep_restore_source, sweep_set_source_message, sweep_source_busy,\n    };\n"),
]

SWEEPER_TOKENS = [("kSweepTwinSource", "g_twin_source")]
SWEEPER = [
    ("std::string g_slot;  // \"\" (null), \"tone0\", or \"source7\"\n",
     "std::string g_slot;  // \"\" (null), \"tone0\", or \"source0\" .. \"source5\" (two tones)\n"),
    ("int64_t g_done = 0;\nint64_t g_total = 0;\n",
     "int64_t g_done = 0;\nint64_t g_total = 0;\n"
     "int g_twin_source = 0;    // the engine source of a sweep of two tones: the first free of 0 to 5, chosen at its start\n"
     "std::string g_stimulus;   // the running sweep's stimulus (\"tone\", \"ccif\", ...); empty while none runs\n"
     "int64_t g_outputs = 0;    // its output mask\n"
     "bool g_has_step = false;  // a step is being measured, at the level and frequency below\n"
     "double g_step_level = 0.0, g_step_freq = 0.0;\n"),
    ("            g_done = static_cast<int64_t>(i);\n"
     "            const SweepStep& st = plan.steps[i];\n"
     "            if (stopped.count(st.outer)) continue;\n",
     "            g_done = static_cast<int64_t>(i);\n"
     "            const SweepStep& st = plan.steps[i];\n"
     "            if (stopped.count(st.outer)) continue;\n"
     "            g_step_level = st.level_dbfs;  // the Generator page names the step its sweep's row plays (Section 26.3)\n"
     "            g_step_freq = st.freq_hz;\n"
     "            g_has_step = true;\n"
     "            G->state_dirty = true;\n"),
    ("    g_running = false;\n    g_slot.clear();\n    g_has_live = false;\n    G->state_dirty = true;\n",
     "    g_running = false;\n    g_slot.clear();\n    g_stimulus.clear();\n    g_outputs = 0;\n    g_has_step = false;\n"
     "    g_has_live = false;\n    G->state_dirty = true;\n"),
    ("    if (!refusal.empty()) {\n        *message = refusal;\n        return;\n    }\n\n    ++g_run;\n",
     "    if (!refusal.empty()) {\n        *message = refusal;\n        return;\n    }\n"
     "    // two tones play on the first of engine sources 0 to 5 (Source 1 to 6) that is neither switched on nor playing\n"
     "    int twin_source = -1;\n"
     "    if (plan.stimulus != STIM_TONE) {\n"
     "        for (int k = 0; k < kSweepTwinSlots && twin_source < 0; ++k)\n"
     "            if (!(g_gen.source_busy && g_gen.source_busy(k))) twin_source = k;\n"
     "        if (twin_source < 0) {\n"
     "            *message = \"Sources 1 to 6 all play: a sweep of two tones needs one of them free (Generator page).\";\n"
     "            return;\n"
     "        }\n"
     "    }\n"
     "\n    ++g_run;\n"),
    ("    g_slot = plan.stimulus == STIM_TONE ? \"tone0\" : (\"source\" + std::to_string(g_twin_source));\n",
     "    if (twin_source >= 0) g_twin_source = twin_source;\n"
     "    g_slot = plan.stimulus == STIM_TONE ? \"tone0\" : (\"source\" + std::to_string(g_twin_source));\n"
     "    g_stimulus = plan.stimulus_name;\n"
     "    g_outputs = static_cast<int64_t>(plan.outputs);\n"
     "    g_has_step = false;\n"),
    ("    g_slot.clear();\n    g_phase = \"idle\";\n",
     "    g_slot.clear();\n    g_stimulus.clear();\n    g_outputs = 0;\n    g_has_step = false;\n    g_phase = \"idle\";\n"),
    ("    if (g_slot.empty()) jset_null(d, o, \"slot\");\n"
     "    else jset_str(d, o, \"slot\", g_slot);\n"
     "    jset_val(d, m, \"sweep\", o);\n",
     "    if (g_slot.empty()) jset_null(d, o, \"slot\");\n"
     "    else jset_str(d, o, \"slot\", g_slot);\n"
     "    // while a sweep runs, its stimulus and outputs and the step being measured, for the Generator page's sweep row\n"
     "    if (g_stimulus.empty()) {\n"
     "        jset_null(d, o, \"stimulus\");\n"
     "        jset_null(d, o, \"outputs\");\n"
     "    } else {\n"
     "        jset_str(d, o, \"stimulus\", g_stimulus);\n"
     "        jset_int(d, o, \"outputs\", g_outputs);\n"
     "    }\n"
     "    if (g_has_step) {\n"
     "        jset_num(d, o, \"level_dbfs\", g_step_level);\n"
     "        jset_num(d, o, \"freq_hz\", g_step_freq);\n"
     "    } else {\n"
     "        jset_null(d, o, \"level_dbfs\");\n"
     "        jset_null(d, o, \"freq_hz\");\n"
     "    }\n"
     "    jset_val(d, m, \"sweep\", o);\n"),
]

SWEEP_CHECK_TOKENS = [("g_src7_msg", "g_src_msg")]
SWEEP_CHECK = [
    ("void fake_set_src_msg(int, const char* msg) { g_src_msg = msg ? msg : \"\"; }\n",
     "void fake_set_src_msg(int, const char* msg) { g_src_msg = msg ? msg : \"\"; }\n"
     "uint32_t g_busy_mask = 0;  // the engine sources the fake generator reports switched on or playing\n"
     "bool fake_source_busy(int k) { return ((g_busy_mask >> k) & 1u) != 0; }\n"),
    ("    gh.set_source_message = fake_set_src_msg;\n",
     "    gh.set_source_message = fake_set_src_msg;\n"
     "    gh.source_busy = fake_source_busy;\n"),
    ("        // Cancel when idle\n",
     "        // Two tones with sources 1 to 6 all playing\n"
     "        g_busy_mask = 0x3F;\n"
     "        g_sent.clear();\n"
     "        handle_json(R\"({\"type\":\"sweep\",\"action\":\"start\",\"levels\":{\"start_dbfs\":-12,\"stop_dbfs\":-12},\"freqs\":{\"start_hz\":19000},\"stimulus\":\"ccif\",\"outputs\":1})\");\n"
     "        check_bool(\"refusal two tones with sources 1 to 6 all playing\",\n"
     "                   !g_sent.empty() && g_sent.back().second.find(\"Sources 1 to 6 all play\") != std::string::npos, true);\n"
     "        g_busy_mask = 0;\n"
     "\n"
     "        // Cancel when idle\n"),
    ("bool fake_copy_range(bool, uint64_t first, uint64_t end, std::vector<float>* out) {\n",
     "bool fake_copy_range(bool, uint64_t first, uint64_t end, std::vector<float>* out) {\n"
     "    if (g_mid_state.empty()) {\n"
     "        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);\n"
     "        yyjson_mut_val* m = yyjson_mut_obj(d);\n"
     "        sweep_state(d, m);\n"
     "        g_mid_state = json_text(d, jget(m, \"sweep\"));\n"
     "        yyjson_mut_doc_free(d);\n"
     "    }\n"),
    ("        yyjson_val* sc = yyjson_obj_get(scenarios, \"tone_level_clip\");\n",
     "        g_mid_state.clear();\n"
     "        yyjson_val* sc = yyjson_obj_get(scenarios, \"tone_level_clip\");\n"),
    ("        check_str(\"tone_level_clip: tone0 message cleared\", g_tone0_msg, \"\");\n",
     "        check_str(\"tone_level_clip: tone0 message cleared\", g_tone0_msg, \"\");\n"
     "        check_mid_state(\"tone_level_clip: the state during the first step (the Generator page's sweep row)\",\n"
     "                        R\"({\"running\":true,\"run\":1,\"phase\":\"measuring\",\"done\":0,\"total\":3,\"slot\":\"tone0\",)\"\n"
     "                        R\"(\"stimulus\":\"tone\",\"outputs\":1,\"level_dbfs\":-20.0,\"freq_hz\":1000.0})\");\n"),
    ("        g_src_msg.clear();\n        yyjson_val* sc = yyjson_obj_get(scenarios, \"twin_ccif\");\n",
     "        g_src_msg.clear();\n"
     "        g_busy_mask = 0x3;  // sources 1 and 2 play: the two tones take source 3, engine source 2\n"
     "        g_mid_state.clear();\n"
     "        yyjson_val* sc = yyjson_obj_get(scenarios, \"twin_ccif\");\n"),
    ("        sweep_wait_idle_for_check();\n\n        check_scenario_cmds(\"twin_ccif\",",
     "        sweep_wait_idle_for_check();\n        g_busy_mask = 0;\n\n        check_scenario_cmds(\"twin_ccif\","),
    ("        check_num(\"twin_ccif: source_stopped hook called for slot 7\", static_cast<double>(g_source_stopped_k), 7.0, 0.0);\n"
     "        check_str(\"twin_ccif: source7 message cleared\", g_src_msg, \"\");\n",
     "        check_num(\"twin_ccif: source_stopped hook called for engine source 2, the first free one\",\n"
     "                  static_cast<double>(g_source_stopped_k), 2.0, 0.0);\n"
     "        check_str(\"twin_ccif: the source's message cleared\", g_src_msg, \"\");\n"
     "        check_mid_state(\"twin_ccif: the state during the step (the Generator page's sweep row)\",\n"
     "                        R\"({\"running\":true,\"run\":1,\"phase\":\"measuring\",\"done\":0,\"total\":1,\"slot\":\"source2\",)\"\n"
     "                        R\"(\"stimulus\":\"ccif\",\"outputs\":1,\"level_dbfs\":-12.0,\"freq_hz\":19000.0})\");\n"),
    ("SweepPoint point_from_json(yyjson_val* o) {\n",
     "std::string g_mid_state;  // the sweep's state record at its first block read, taken inside the sweep\n"
     "\n"
     "// The state record taken inside the sweep (g_mid_state) against the expected one, given as JSON text.\n"
     "void check_mid_state(const std::string& name, const char* expected) {\n"
     "    yyjson_doc* ex = yyjson_read(expected, std::strlen(expected), 0);\n"
     "    check_json_text(name, g_mid_state, yyjson_doc_get_root(ex), 0.0, 0.0);\n"
     "    yyjson_doc_free(ex);\n"
     "}\n"
     "\n"
     "SweepPoint point_from_json(yyjson_val* o) {\n"),
]

# the reference data: a sweep that has ended has no stimulus, outputs or step (both scenarios' final states); the
# two-tone scenario's code 40 and code 41 go to engine source 2, the first free one there
REF_STATE = ("    \"slot\": null\n   }",
             "    \"slot\": null,\n    \"stimulus\": null,\n    \"outputs\": null,\n    \"level_dbfs\": null,\n"
             "    \"freq_hz\": null\n   }")
REF_TARGET = ("\"target\": 7,", "\"target\": 2,")

GEN_JS = [
    ("const rowName = i => inputOf(i) >= 0 ? `Input ${inputOf(i) + 1}` : i === 0 ? \"Tone generator\" :\n"
     "    i <= SOURCES ? `Source ${i}` : i === FRA_ROW ? \"FRA stimulus\" : `Tone ${xk(i) + 1}`;\n"
     "const record = i => i === 0 ? state.tone : i <= SOURCES ? state.sources[i - 1] : i === FRA_ROW ? fraRecord() :\n"
     "    xtone(xk(i));\n"
     "const plays = i => i === 0 ? !!state.tone.on : i <= SOURCES ? !!(state.sources[i - 1].on || state.sources[i - 1].playing) :\n"
     "    !!record(i).on;\n",
     "// The row a sweep of the Sweeps page holds while it runs (interfaces.md, Sections 8.1 and 26.3): the tone generator\n"
     "// for one tone, for two tones the first of Source 1 to 6 that was free; null when no sweep runs. That row is shown as\n"
     "// \"Sweep stimulus\" with the sweep's outputs until the sweep ends and the slot's own settings come back.\n"
     "const sweepRow = () => state && state.sweep && state.sweep.running && state.sweep.slot ? rowOf(state.sweep.slot) : null;\n"
     "const heldBySweep = i => i !== null && i === sweepRow();\n"
     "const sweepRecord = () => ({channels: state.sweep.outputs || 0, on: true});\n"
     "const rowsKey = list => list.join(\",\") + \"|\" + sweepRow();  // a row the sweep takes or gives back is built again\n"
     "const rowName = i => heldBySweep(i) ? \"Sweep stimulus\" : inputOf(i) >= 0 ? `Input ${inputOf(i) + 1}` :\n"
     "    i === 0 ? \"Tone generator\" : i <= SOURCES ? `Source ${i}` : i === FRA_ROW ? \"FRA stimulus\" : `Tone ${xk(i) + 1}`;\n"
     "const record = i => heldBySweep(i) ? sweepRecord() : i === 0 ? state.tone : i <= SOURCES ? state.sources[i - 1] :\n"
     "    i === FRA_ROW ? fraRecord() : xtone(xk(i));\n"
     "const plays = i => heldBySweep(i) || (i === 0 ? !!state.tone.on :\n"
     "    i <= SOURCES ? !!(state.sources[i - 1].on || state.sources[i - 1].playing) : !!record(i).on);\n"),
    ("        return [...ins, 0, ...list.filter(i => i !== 0 && i !== FRA_ROW && inputOf(i) < 0), FRA_ROW];\n",
     "        const rest = list.filter(i => i !== 0 && i !== FRA_ROW && inputOf(i) < 0);\n"
     "        const held = sweepRow();  // the sweep's row is shown while the sweep runs, also when it was not added\n"
     "        if (held !== null && held !== 0 && inputOf(held) < 0 && !rest.includes(held)) rest.push(held);\n"
     "        return [...ins, 0, ...rest, FRA_ROW];\n"),
    ("    builtRows = list.join(\",\");\n",
     "    builtRows = rowsKey(list);\n"),
    ("    if (C !== built || list.join(\",\") !== builtRows) {\n",
     "    if (C !== built || rowsKey(list) !== builtRows) {\n"),
    ("        on.title = i === FRA_ROW ? \"Plays while a frequency-response measurement runs (FRA page)\" :\n"
     "            `${rowName(i)}: on or off`;\n"
     "        on.disabled = i === FRA_ROW;\n",
     "        const held = heldBySweep(i);\n"
     "        on.title = i === FRA_ROW ? \"Plays while a frequency-response measurement runs (FRA page)\" :\n"
     "            held ? \"Plays while the sweep on the Sweeps page runs\" : `${rowName(i)}: on or off`;\n"
     "        on.disabled = i === FRA_ROW || held;\n"),
    ("        edit.textContent = i === FRA_ROW ? \"FRA page…\" : \"Settings…\";\n"
     "        edit.setAttribute(\"aria-label\", rowName(i) + \" settings\");\n",
     "        edit.textContent = i === FRA_ROW ? \"FRA page…\" : held ? \"Sweeps page…\" : \"Settings…\";\n"
     "        edit.setAttribute(\"aria-label\", rowName(i) + \" settings\");\n"
     "        if (held) {  // the sweep's row: a dashed border, and the slot it plays on in the block's tooltip\n"
     "            b.classList.add(\"held\");\n"
     "            b.title = \"The sweep on the Sweeps page plays on \" + (i === 0 ? \"the tone generator\" : `Source ${i}`) +\n"
     "                \"'s slot until it ends; that row's own settings come back afterwards\";\n"
     "        }\n"),
    ("        if (i !== 0 && i !== FRA_ROW && inputOf(i) < 0) {  // the tone generator, the excitation and the inputs stay\n",
     "        if (i !== 0 && i !== FRA_ROW && inputOf(i) < 0 && !held) {  // the tone generator, the excitation, the inputs\n"
     "            // and the sweep's row stay\n"),
    ("            cb.title = `${rowName(i)} to output ${j + 1}`;\n",
     "            cb.title = `${rowName(i)} to output ${j + 1}`;\n"
     "            cb.disabled = held;  // the sweep's outputs are set on the Sweeps page\n"),
    ("    if (i === FRA_ROW) return;  // the excitation follows the measurement\n",
     "    if (i === FRA_ROW || heldBySweep(i)) return;  // the excitation follows the measurement, the sweep's row the sweep\n"),
    ("function route(i, j, cb) {\n    if (!state) return;\n",
     "function route(i, j, cb) {\n    if (!state || heldBySweep(i)) return;\n"),
    ("        window.open(\"/fra\", \"scm-fra\");\n        return;\n    }\n",
     "        window.open(\"/fra\", \"scm-fra\");\n        return;\n    }\n"
     "    if (heldBySweep(i)) {  // the sweep's settings are on its own page\n"
     "        window.open(\"/sweeps\", \"scm-sweeps\");\n        return;\n    }\n"),
    ("        const lines = i === 0 ? toneSummary(rc) : i <= SOURCES ? sourceSummary(rc, unitsOf(rc), inputOf(i) >= 0) :\n"
     "            i === FRA_ROW ? fraSummary(m) : xtoneSummary(rc);\n",
     "        const lines = heldBySweep(i) ? sweepSummary(m) : i === 0 ? toneSummary(rc) :\n"
     "            i <= SOURCES ? sourceSummary(rc, unitsOf(rc), inputOf(i) >= 0) : i === FRA_ROW ? fraSummary(m) :\n"
     "            xtoneSummary(rc);\n"),
    ("        if (i !== FRA_ROW) {\n            const said = own(m, replyPath(i), rc.message), kind = replyKind(said);\n",
     "        if (i !== FRA_ROW && !heldBySweep(i)) {  // the sweep's row has no replies of its own\n"
     "            const said = own(m, replyPath(i), rc.message), kind = replyKind(said);\n"),
    ("function fraSummary(m) {\n",
     "// The sweep's row (sweepRow): the stimulus at the step being measured, and how far the sweep has come.\n"
     "const SWEEP_STIMULI = {tone: \"Tone\", smpte: \"SMPTE two tones\", din: \"DIN two tones\", aes17: \"AES17 two tones\",\n"
     "                       ccif: \"CCIF two tones\"};\n"
     "function sweepSummary(m) {\n"
     "    const s = m.sweep, name = SWEEP_STIMULI[s.stimulus] || \"Sweep\";\n"
     "    const at = typeof s.freq_hz === \"number\" && typeof s.level_dbfs === \"number\" ?\n"
     "        `, ${hz(s.freq_hz)}, ${s.level_dbfs.toFixed(1)} dBFS` : \"\";\n"
     "    return [name + at, s.total > 0 ? `Step ${Math.min(s.done + 1, s.total)} of ${s.total}` : \"Starting\"];\n"
     "}\n"
     "\n"
     "function fraSummary(m) {\n"),
]

GEN_CSS = [
    (".junction.playing { outline: 2px solid var(--accent-dark1); outline-offset: 1px; }\n",
     ".junction.playing { outline: 2px solid var(--accent-dark1); outline-offset: 1px; }\n"
     "/* The row a sweep of the Sweeps page holds while it runs (\"Sweep stimulus\"): dashed, as lent for the sweep. */\n"
     ".block.held { border-style: dashed; }\n"),
]

SWEEPS_HTML = [
    ("Two tones: a multitone on engine source 8 (the Generator page's Input 2 row), each tone",
     "Two tones: a multitone on the first of Source 1 to 6 that is neither on nor playing (its row on the Generator "
     "page reads Sweep stimulus meanwhile; with all six playing the sweep is refused), each tone"),
]

PAGE_CHECK = [
    ("console.log(failed.length ? `${failed.length} checks failed: ${failed.join(\"; \")}` : \"all checks passed\");\n",
     "// The row a sweep of the Sweeps page holds while it runs (interfaces.md, Sections 8.1 and 26.3)\n"
     "{\n"
     "    console.log(\"the sweep's row\");\n"
     "    for (const id of [\"src-dialog\", \"tone-dialog\"]) if (elements[id].open) elements[id].close();\n"
     "    const opened = [];\n"
     "    sandbox.window.open = (url, name) => { opened.push([url, name]); };\n"
     "    // one input channel; a sweep of one tone on the tone generator\n"
     "    const sweeping = (slot, stimulus, outputs, f, level, inCh) => {\n"
     "        const s = inState(ROWS_IN, false, inCh);\n"
     "        s.sweep = {running: true, run: 4, phase: \"measuring\", done: 2, total: 7, slot, stimulus, outputs,\n"
     "                   level_dbfs: level, freq_hz: f};\n"
     "        return s;\n"
     "    };\n"
     "    const blockOf = name => dg().find(e => e.className.split(\" \").includes(\"block\") &&\n"
     "        (e.children || []).some(k => k.className === \"block-head\" && k.textContent.includes(name)));\n"
     "    const linesOf = b => b.children.filter(k => /block-text/.test(k.className)).map(k => k.textContent);\n"
     "    const juncs = () => dg().filter(e => e.className.split(\" \").includes(\"junction\"));\n"
     "    deliver(JSON.stringify(sweeping(\"tone0\", \"tone\", 2, 1000, -20, 1)));\n"
     "    check(\"a sweep on the tone generator: its row named Sweep stimulus (1 = 'Input 1|Sweep stimulus|Source 1|FRA stimulus')\",\n"
     "          rowNames().join(\"|\") === \"Input 1|Sweep stimulus|Source 1|FRA stimulus\" ? 1 : 0, 1, 0);\n"
     "    const held = blockOf(\"Sweep stimulus\");\n"
     "    const heldOn = held.children[0].children[0].children[0], heldBtn = held.children[0].children[1].children[0];\n"
     "    check(\"the sweep's row: dashed (class held), its On box ticked and disabled, a Sweeps page button (1 = yes)\",\n"
     "          held.className.split(\" \").includes(\"held\") && heldOn.checked && heldOn.disabled &&\n"
     "          heldBtn.textContent === \"Sweeps page…\" ? 1 : 0, 1, 0);\n"
     "    check(\"the sweep's row reads the stimulus at the step and the step (1 = 'Tone, 1 kHz, -20.0 dBFS|Step 3 of 7')\",\n"
     "          linesOf(held).join(\"|\") === \"Tone, 1 kHz, -20.0 dBFS|Step 3 of 7\" ? 1 : 0, 1, 0);\n"
     "    check(\"the block's tooltip names the tone generator's slot (1 = yes)\",\n"
     "          /the tone generator's slot until it ends/.test(held.title) ? 1 : 0, 1, 0);\n"
     "    // rows: Input 1, Sweep stimulus, Source 1, FRA stimulus; two outputs: the sweep's row's crossings are 2 and 3\n"
     "    check(\"the sweep's crossings: output 2 only (its mask 2), both disabled; the others enabled (1 = yes)\",\n"
     "          !juncs()[2].checked && juncs()[3].checked && juncs()[2].disabled && juncs()[3].disabled &&\n"
     "          !juncs()[0].disabled && !juncs()[4].disabled ? 1 : 0, 1, 0);\n"
     "    let nS = sent.length;\n"
     "    fire(heldBtn, \"click\");\n"
     "    check(\"Sweeps page… opens the Sweeps page and sends nothing (1 = yes)\",\n"
     "          opened.length === 1 && opened[0][0] === \"/sweeps\" && sent.length === nS ? 1 : 0, 1, 0);\n"
     "    fire(juncs()[2], \"change\");\n"
     "    check(\"a crossing of the sweep's row sends nothing (count)\", sent.length - nS, 0, 0);\n"
     "    check(\"no settings dialog opened for the sweep's row (1 = yes)\",\n"
     "          !elements[\"tone-dialog\"].open && !elements[\"src-dialog\"].open ? 1 : 0, 1, 0);\n"
     "    // the next step: the same rows, the lines follow\n"
     "    const st2 = sweeping(\"tone0\", \"tone\", 2, 2000, -10, 1);\n"
     "    st2.sweep.done = 3;\n"
     "    deliver(JSON.stringify(st2));\n"
     "    check(\"the next step: the lines follow (1 = 'Tone, 2 kHz, -10.0 dBFS|Step 4 of 7')\",\n"
     "          linesOf(blockOf(\"Sweep stimulus\")).join(\"|\") === \"Tone, 2 kHz, -10.0 dBFS|Step 4 of 7\" ? 1 : 0, 1, 0);\n"
     "    // two tones on the first free source slot, here Source 3 (engine source 2), not added to the page; two input\n"
     "    // channels: both inputs' rows stay as they are\n"
     "    deliver(JSON.stringify(sweeping(\"source2\", \"ccif\", 1, 19000, -12)));\n"
     "    check(\"a two-tone sweep on Source 3, not added: shown as Sweep stimulus before the FRA stimulus (1 = yes)\",\n"
     "          rowNames().join(\"|\") === \"Input 1|Input 2|Tone generator|Source 1|Sweep stimulus|FRA stimulus\" ? 1 : 0,\n"
     "          1, 0);\n"
     "    check(\"its lines (1 = 'CCIF two tones, 19 kHz, -12.0 dBFS|Step 3 of 7')\",\n"
     "          linesOf(blockOf(\"Sweep stimulus\")).join(\"|\") === \"CCIF two tones, 19 kHz, -12.0 dBFS|Step 3 of 7\" ? 1 : 0,\n"
     "          1, 0);\n"
     "    check(\"its tooltip names Source 3's slot (1 = yes)\",\n"
     "          /on Source 3's slot until it ends/.test(blockOf(\"Sweep stimulus\").title) ? 1 : 0, 1, 0);\n"
     "    check(\"the sweep's row has no remove button; Source 1 keeps its own (1 = yes)\",\n"
     "          !blockOf(\"Sweep stimulus\").children[0].children[1].children.some(k => k.className === \"row-remove\") &&\n"
     "          dg().filter(e => e.className === \"row-remove\").length === 1 ? 1 : 0, 1, 0);\n"
     "    check(\"both inputs' symbols stay (1 = 'Input 1|Input 2')\",\n"
     "          dg().filter(e => e.className.split(\" \").includes(\"in-label\")).map(e => e.title).join(\"|\") ===\n"
     "          \"Input 1|Input 2\" ? 1 : 0, 1, 0);\n"
     "    // the sweep ends: every row is its own again, and Source 3, not added, goes\n"
     "    const ended = inState(ROWS_IN, false);\n"
     "    ended.sweep = {running: false, run: 4, phase: \"complete\", done: 7, total: 7, slot: null, stimulus: null,\n"
     "                   outputs: null, level_dbfs: null, freq_hz: null};\n"
     "    deliver(JSON.stringify(ended));\n"
     "    check(\"the sweep ended: the rows are their own again (1 = 'Input 1|Input 2|Tone generator|Source 1|FRA stimulus')\",\n"
     "          rowNames().join(\"|\") === \"Input 1|Input 2|Tone generator|Source 1|FRA stimulus\" ? 1 : 0, 1, 0);\n"
     "    check(\"no row dashed and no crossing disabled (1 = yes)\",\n"
     "          !dg().some(e => e.className.split(\" \").includes(\"held\")) && !juncs().some(c => c.disabled) ? 1 : 0, 1, 0);\n"
     "}\n"
     "\n"
     "console.log(failed.length ? `${failed.length} checks failed: ${failed.join(\"; \")}` : \"all checks passed\");\n"),
]

CONTRACT = [
    ("  of the main page's source panel, shown only where they apply (Section 9.1).\n- **Routing.**",
     "  of the main page's source panel, shown only where they apply (Section 9.1).\n"
     "- **The sweep's row.** A sweep of the Sweeps page plays on the tone generator (one tone) or on the first of Source 1\n"
     "  to 6 that is neither switched on nor playing (two tones), and gives the slot's own settings back when it ends\n"
     "  (Section 26.3); the inputs' rows are never taken. While it runs, that row (`state.sweep.slot`) is shown as \"Sweep\n"
     "  stimulus\", also when it was not added to the page (then before the FRA stimulus): its On box ticked and disabled,\n"
     "  a Sweeps page button in place of Settings, no remove button, a dashed border, its two lines the stimulus at the\n"
     "  step being measured (\"Tone, 1 kHz, −20.0 dBFS\" or \"CCIF two tones, 19 kHz, −12.0 dBFS\") and \"Step n of N\", and\n"
     "  its crossings the sweep's `outputs`, disabled; the block's tooltip names the slot. The row has no replies of its\n"
     "  own meanwhile; its name, settings and replies come back when the sweep ends.\n"
     "- **Routing.**"),
    ("as a multitone locked to the FFT's bins (code 40, kind 9) on source 8 (engine source number 7), whose settings are kept and put back in the same\n",
     "as a multitone locked to the FFT's bins (code 40, kind 9) on the first of sources 1 to 6 (engine source numbers 0 to\n"
     "5) that is neither switched on nor playing, a start being refused when all six play, whose settings are kept and put\n"
     "back in the same\n"),
    ("for the view `sweep`, and the state message carries `sweep` (`running`, `run`, `phase`, `done`, `total` and `slot`,\n"
     "`tone0` or `source7` while a sweep plays there),",
     "for the view `sweep`, and the state message carries `sweep` (`running`, `run`, `phase`, `done`, `total` and `slot`,\n"
     "`tone0`, or `source0` to `source5` for two tones, while a sweep plays there; and, null when no sweep runs,\n"
     "`stimulus` (`tone`, `smpte`, `din`, `aes17` or `ccif`) and `outputs` (the output mask) of the sweep running, and\n"
     "`level_dbfs` and `freq_hz` of the step being measured, the state being sent again at each step, for the Generator\n"
     "page's sweep row, Section 8.1),"),
    (r"$a_\mathrm{low} + a_\mathrm{high}$), on engine source 7, with a period",
     r"$a_\mathrm{low} + a_\mathrm{high}$), on that source, with a period"),
    ("settings, or source 7's record, are kept at the start;",
     "settings, or the source's record, are kept at the start;"),
    ("or is switched off (code 21), and source 7 plays its own source again",
     "or is switched off (code 21), and the source plays its own source again"),
    ("its bursts) or is switched off (code 41). Source 7 is the Generator page's Input 2 row (Section 25.5), whose\n"
     "pass-through stops while a twin-tone sweep plays there. While a sweep plays,",
     "its bursts) or is switched off (code 41). The inputs' rows (sources 7 and 8, Section 25.5) are never taken, and on\n"
     "the Generator page the row taken reads \"Sweep stimulus\" meanwhile (Section 8.1). While a sweep plays,"),
    ("message for source 7, an FRA start", "message for its source, an FRA start"),
    ("(tone 1 for a tone, source 8 otherwise)", "(tone 1 for a tone, the source taken otherwise)"),
]

INDEX = [
    ("| `frontend_edits/layout_polish.py` |",
     "| `frontend_edits/sweep_row_label.py` | The Generator page names the row a sweep of the Sweeps page holds \"Sweep stimulus\" while it runs (Sweeps page button, On box and crossings disabled, the sweep's outputs, no remove button, dashed border, the step's stimulus and count, shown also when not added); two tones play on the first of Source 1 to 6 that is free, never on an input's row; the gateway's `sweep` state gains `stimulus`, `outputs`, `level_dbfs`, `freq_hz` and is sent at each step; the generator's source_busy hook; checks (sweep_check, its reference data, the page check), the Sweeps page's help, interfaces Sections 8.1 and 26.3. Run from the repository root. | Historical |\n"
     "| `frontend_edits/layout_polish.py` |"),
]


def apply(path, reps, tokens=(), count=1):
    raw = open(path, encoding="utf-8", newline="").read()
    crlf = CRLF in raw
    t = raw.replace(CRLF, LF)
    for old, new in tokens:
        t = t.replace(old, new)
    for old, new in reps:
        if new in t:  # already applied (a new text may contain its old one)
            continue
        n = t.count(old)
        if n != count:
            raise SystemExit(f"{path}: found {n} times (want {count}): {old[:80]!r}")
        t = t.replace(old, new)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(LF, CRLF) if crlf else t)
    print("done:", path)


def main():
    apply(Path("gateway/src/sweep_calc.h"), SWEEP_CALC_H)
    apply(Path("gateway/src/sweeper.h"), SWEEPER_H)
    apply(Path("gateway/src/wiring.cpp"), WIRING)
    apply(Path("gateway/src/sweeper.cpp"), SWEEPER, SWEEPER_TOKENS)
    apply(Path("gateway/checks/sweep_check.cpp"), SWEEP_CHECK, SWEEP_CHECK_TOKENS)
    apply(Path("gateway/checks/data/sweep_calc.json"), [REF_STATE, REF_TARGET], count=2)
    apply(Path("frontend/web/generator.js"), GEN_JS)
    apply(Path("frontend/web/generator.css"), GEN_CSS)
    apply(Path("frontend/web/sweeps.html"), SWEEPS_HTML)
    apply(Path("frontend/checks/generator_page_check.js"), PAGE_CHECK)
    apply(Path("notes/framework/interfaces.md"), CONTRACT)
    apply(Path("notes/framework/scripts_archive/README.md"), INDEX)


if __name__ == "__main__":
    main()

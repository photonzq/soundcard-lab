// The filter on each generator source and the rows of the Generator page (a port of frontend/gateway.py's _gf_*,
// _check_genfilters, _genfilter_message, _gf_send_view, _gf_build_view, _gf_state, _gen_* and _gen_state;
// framework_plan.md, Section 31; interfaces.md, Sections 25.4 and 25.5). The designs are genfilter_design.cpp's.
//
// Per filter slot name ("tone0", "source3", "fra") the gateway keeps the blocks applied, their design, the output
// (mapping, generation, rate) it was loaded for ("key"; none: not in the engine) and the output whose load was refused
// ("tried"), since a new output stream or rate removes every filter in the engine; the last reply per slot; the
// output seen last; the slots' bits of code 43; previews waiting per page. The slots are kept in the order they were
// applied, as the Python gateway's dictionary keeps them, since a load again goes through them in that order.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>

#include "command_ring.h"
#include "defaults.h"
#include "generator.h"
#include "genfilter_design.h"
#include "genmod.h"
#include "gw.h"
#include "modules.h"

// The output stream as the engine has it: a change of it means the engine has removed every generator filter
// (Section 25.3).
struct OutKey {
    bool valid;
    std::string mapping;
    uint32_t generation, rate;
};

static bool same_key(const OutKey& a, const OutKey& b) {
    if (a.valid != b.valid) return false;
    return !a.valid || (a.mapping == b.mapping && a.generation == b.generation && a.rate == b.rate);
}

struct GfEntry {
    std::string slot;
    std::vector<GfBlock> blocks;
    GfDesign design;
    OutKey key, tried;
};

struct PendingView {
    bool has;
    std::string slot, blocks;  // the slot and the blocks (JSON text) of the newest request waiting
};

static std::vector<GfEntry> g_gf;
// the last reply per slot, in first-reply order, each tagged with the page whose request it answers (reply.h)
static std::vector<std::pair<std::string, GwReply>> g_messages;
static OutKey g_key = {false, "", 0, 0};
static double g_rate = 0.0;  // the output's rate as last seen, for previews while there is no output stream
static int64_t g_load = 0;
static bool g_busy = false;  // a load is under way: the loads of all slots go one after the other
static bool g_reloading = false;
static bool g_bits_known = false;
static uint32_t g_bits = 0;
static std::map<int, PendingView> g_views;
// The rows of the Generator page's diagram (interfaces.md, Section 25.5): the slots the user added, in order. The tone
// generator and the FRA stimulus are always shown; so is every slot that plays or has a filter.
static std::vector<std::string> g_added;
static int g_tasks = 0;
static bool g_record = false;
static std::vector<std::string> g_sent;

static GfEntry* find_entry(const std::string& slot) {
    for (GfEntry& e : g_gf)
        if (e.slot == slot) return &e;
    return nullptr;
}

static void put_entry(const std::string& slot, const std::vector<GfBlock>& blocks, const GfDesign& d, const OutKey& key) {
    GfEntry* e = find_entry(slot);
    if (e == nullptr) {
        g_gf.push_back(GfEntry());
        e = &g_gf.back();
        e->slot = slot;
    }
    e->blocks = blocks;
    e->design = d;
    e->key = key;
    e->tried = OutKey{false, "", 0, 0};
}

static void pop_entry(const std::string& slot) {
    for (size_t i = 0; i < g_gf.size(); ++i)
        if (g_gf[i].slot == slot) {
            g_gf.erase(g_gf.begin() + i);
            return;
        }
}

static GwReply message_of(const std::string& slot) {
    for (const auto& e : g_messages)
        if (e.first == slot) return e.second;
    return GwReply();
}

// A reply in a message of its own goes to the page that asked alone (interfaces.md, Section 8.3). Pages are numbered
// from 1, so page 0 is a request no page sent (a check's): it has no one to answer, and the reply goes to no page
// (the Python gateway's _send_to sent it to every page).
static void send_to(int page, const std::string& text) {
    if (g_record) g_sent.push_back(text);
    if (page > 0) send_page(page, text, false);
}

void genfilter_record_sends(bool on) {
    g_record = on;
    g_sent.clear();
}

std::vector<std::string> genfilter_take_sent() {
    std::vector<std::string> out;
    out.swap(g_sent);
    return out;
}

int genfilter_tasks() { return g_tasks; }
bool genfilter_has_bits() { return g_bits_known; }
uint32_t genfilter_bits() { return g_bits; }

void genfilter_set_bits(bool known, uint32_t bits) {
    g_bits_known = known;
    g_bits = bits;
}

// ---- the output ---------------------------------------------------------------------------------------------------------

// The output stream as (mapping, generation, rate), or none without one.
static OutKey gf_output() {
    OutKey k{false, "", 0, 0};
    int o = gw_output_slot();
    if (o < 0) return k;
    const StreamStatus& s = G->state.streams[o];
    if (s.sample_rate <= 0) return k;
    k.valid = true;
    k.mapping = field_text(s.stream_mapping, sizeof(s.stream_mapping));
    k.generation = s.generation;
    k.rate = s.sample_rate;
    return k;
}

// The output's rate and whether there is an output; without an output stream the rate seen last, or 48 kHz, so that the
// editor still shows a response (a filter is designed again for the output's rate when it is loaded).
static double gf_fs(bool* live) {
    OutKey key = gf_output();
    *live = key.valid;
    if (key.valid) return static_cast<double>(key.rate);
    return g_rate != 0.0 ? g_rate : 48000.0;
}

static void gf_lock() {
    while (g_busy) gw_sleep(0.002);
    g_busy = true;
}

static void gf_unlock() { g_busy = false; }

// A design made with the lock released (the Python gateway's asyncio.to_thread): it reads no shared state.
static void design_unlocked(yyjson_val* raw, const std::vector<GfBlock>* blocks, double fs, GfDesign* d) {
    gw_unlock();
    if (blocks != nullptr)
        gfd_design(*blocks, fs, d);
    else
        gfd_design_json(raw, fs, d);
    gw_lock();
}

static std::string gf_say(const std::string& slot, const std::string& text) {
    bool found = false;
    for (auto& e : g_messages)
        if (e.first == slot) {
            e.second = text;
            found = true;
        }
    if (!found) {
        g_messages.push_back({slot, GwReply()});
        g_messages.back().second = text;
    }
    G->state_dirty = true;
    gw_log("generator filter %s: %s", slot.c_str(), text.c_str());
    return text;
}

// A reply that a later try may not meet: no engine or no answer, no output stream (1), a full queue (4).
static bool gf_transient(const CmdResult& r) { return r.status != CS_DONE || r.result_code == 1 || r.result_code == 4; }

// A slot's bit of code 43 as an accepted command leaves it, until the next status reads it again.
static void gf_bit(const std::string& slot, bool on) {
    if (!g_bits_known) return;
    uint32_t f = 1u << gfd_slot_index(slot);
    g_bits = on ? (g_bits | f) : (g_bits & ~f);
}

static std::string join(const std::vector<std::string>& v, const char* sep) {
    std::string s;
    for (size_t i = 0; i < v.size(); ++i) s += (i ? sep : "") + v[i];
    return s;
}

static std::string notes_of(const GfDesign& d) {  // bands left out: said, but no reason to refuse
    std::string s;
    for (const std::string& p : d.problems) s += "; " + p;
    return s;
}

// Load one design into the engine: its sections (code 93) and its taps eight at a time (code 94) under a new load
// number, then apply it (code 95). False with the reply, and whether a later try may succeed, when refused.
static bool gf_send(const std::string& slot, const GfDesign& d, double fs, std::string* reply, bool* transient) {
    uint32_t f = static_cast<uint32_t>(gfd_slot_index(slot));
    int64_t load = ++g_load;
    std::vector<std::array<double, 5>> rows = gfd_rows(d);
    for (size_t k = 0; k < rows.size(); ++k) {
        std::vector<double> args(rows[k].begin(), rows[k].end());
        CmdResult r = gw_cmd_v(CMD_GEN_FILTER_LOAD, f, args, {static_cast<int64_t>(k), load}, "", 2.0);
        if (!cmd_ok(&r)) {
            *reply = "a section was " + gw_said(r);
            *transient = gf_transient(r);
            return false;
        }
    }
    for (const GfTapGroup& g : gfd_tap_groups(d)) {
        std::vector<double> args(g.taps.begin(), g.taps.end());
        CmdResult r = gw_cmd_v(CMD_GEN_FILTER_TAPS, f, args, {g.first, load}, "", 2.0);
        if (!cmd_ok(&r)) {
            *reply = "taps were " + gw_said(r);
            *transient = gf_transient(r);
            return false;
        }
    }
    CmdResult r = gw_cmd_v(CMD_GEN_FILTER_APPLY, f, {fs}, {d.sections, load, d.parallel, d.length}, "", 2.0);
    if (!cmd_ok(&r)) {
        *reply = gw_said(r);
        *transient = gf_transient(r);
        return false;
    }
    *reply = r.reply;
    *transient = false;
    return true;
}

// Remove a slot's filter (code 96). Without an output stream the engine holds none, so it is only forgotten here.
static std::string gf_off(const std::string& slot) {
    gf_lock();
    if (G->engine && gf_output().valid) {
        CmdResult r = gw_cmd(CMD_GEN_FILTER_OFF, static_cast<uint32_t>(gfd_slot_index(slot)));
        if (!cmd_ok(&r) && r.result_code != 1) {
            std::string t = gf_say(slot, gw_said(r) + (find_entry(slot) ? "; the filter stays" : ""));
            gf_unlock();
            return t;
        }
    }
    pop_entry(slot);
    gf_bit(slot, false);
    std::string t = gf_say(slot, "off");
    gf_unlock();
    return t;
}

// Design a slot's blocks at the output's rate and load them. A design or a load that is refused leaves the slot's
// filter as it was; without an engine or an output stream the blocks are kept and loaded when there is one. A list of
// bypassed blocks only is kept, and the slot plays unfiltered. The blocks come from a page (raw) or from another slot
// (stored, a row's convert).
static std::string gf_apply(const std::string& slot, yyjson_val* raw, const std::vector<GfBlock>* stored) {
    bool empty = stored != nullptr ? stored->empty()
                                   : (raw == nullptr || yyjson_is_null(raw) || (yyjson_is_arr(raw) && yyjson_arr_size(raw) == 0));
    if (empty) return gf_off(slot);  // nothing to apply: the same as Off
    gf_lock();
    bool live;
    double fs = gf_fs(&live);
    GfDesign d;
    design_unlocked(raw, stored, fs, &d);
    std::string out;
    if (!d.ok) {
        out = gf_say(slot, "refused: " + join(d.problems, "; ") + (find_entry(slot) ? "; the previous filter stays" : ""));
        gf_unlock();
        return out;
    }
    std::string notes = notes_of(d);
    if (!G->engine || !live) {
        put_entry(slot, d.blocks, d, OutKey{false, "", 0, 0});
        out = gf_say(slot, "kept; loaded when the engine has an output stream" + notes);
        gf_unlock();
        return out;
    }
    OutKey key = gf_output();
    if (!gfd_active(d)) {
        CmdResult r = gw_cmd(CMD_GEN_FILTER_OFF, static_cast<uint32_t>(gfd_slot_index(slot)));
        if (!cmd_ok(&r)) {
            out = gf_say(slot, gw_said(r));
            gf_unlock();
            return out;
        }
        put_entry(slot, d.blocks, d, key);
        gf_bit(slot, false);
        out = gf_say(slot, "every block bypassed: plays unfiltered");
        gf_unlock();
        return out;
    }
    std::string reply;
    bool transient;
    if (!gf_send(slot, d, fs, &reply, &transient)) {
        out = gf_say(slot, reply + (find_entry(slot) ? "; the previous filter stays" : ""));
        gf_unlock();
        return out;
    }
    put_entry(slot, d.blocks, d, key);
    gf_bit(slot, true);
    out = gf_say(slot, "applied: " + d.summary + notes);
    gf_unlock();
    return out;
}

// Every slot's filter designed for the output's rate and loaded again (Section 25.4).
static void gf_reload_all() {
    gf_lock();
    OutKey key = gf_output();
    if (key.valid && G->engine) {
        double fs = static_cast<double>(key.rate);
        std::vector<std::string> slots;
        for (const GfEntry& e : g_gf) slots.push_back(e.slot);
        for (const std::string& slot : slots) {
            GfEntry* e = find_entry(slot);
            if (e == nullptr || same_key(e->key, key) || same_key(e->tried, key)) continue;
            std::vector<GfBlock> blocks = e->blocks;
            GfDesign d;
            design_unlocked(nullptr, &blocks, fs, &d);
            e = find_entry(slot);
            if (e == nullptr) continue;
            if (!d.ok) {
                e->tried = key;
                gf_say(slot, "not loaded at " + gfd_fmt_g(fs) + " Hz: " + join(d.problems, "; "));
                continue;
            }
            if (!gfd_active(d)) {  // the engine starts every slot unfiltered: nothing to send
                e->design = d;
                e->key = key;
                e->tried = OutKey{false, "", 0, 0};
                continue;
            }
            std::string reply;
            bool transient;
            bool ok = gf_send(slot, d, fs, &reply, &transient);
            e = find_entry(slot);
            if (e == nullptr) continue;
            if (ok) {
                e->design = d;
                e->key = key;
                e->tried = OutKey{false, "", 0, 0};
                gf_say(slot, "loaded for " + gfd_fmt_g(fs) + " Hz: " + d.summary + notes_of(d));
            } else {
                if (!transient) e->tried = key;
                gf_say(slot, "not loaded: " + reply);
            }
        }
    }
    gf_unlock();
    g_reloading = false;
    G->state_dirty = true;
}

// Load again every slot's filter that the engine does not have for this output: after a new engine, output stream or
// sample rate (Section 25.4). A load the engine refused for this output is not tried again until the output changes;
// one that met a full queue or no stream is tried again at the next check.
void genfilter_check() {
    genmod_check();  // the rows' modulation, sent again where the engine lacks it (genmod.h)
    OutKey key = gf_output();
    if (key.valid) g_rate = static_cast<double>(key.rate);
    if (!same_key(key, g_key)) {
        g_key = key;
        G->state_dirty = true;
    }
    if (!key.valid || g_reloading) return;
    bool any = false;
    for (const GfEntry& e : g_gf) any = any || (!same_key(e.key, key) && !same_key(e.tried, key));
    if (!any) return;
    g_reloading = true;
    ++g_tasks;
    gw_spawn([]() {
        gf_reload_all();
        --g_tasks;
    });
}

// ---- previews ---------------------------------------------------------------------------------------------------------------

// {type: "genfilter_view", slot, fs, output (false: no output stream, designed at the rate seen last or 48 kHz), ok,
// summary, sections, parallel, taps, delay_ms, streaming_ok, problems, f, mag_db, phase_deg, gd_ms, roots (the poles
// and zeros for the editor's map, framework_plan.md Section 32.6)}: the blocks the page is editing, designed but not
// loaded.
static void gf_build_view(const PendingView& req, int page) {
    bool live;
    double fs = gf_fs(&live);
    std::string slot = req.slot, blocks_text = req.blocks;
    gw_unlock();
    yyjson_doc* bd = yyjson_read(blocks_text.data(), blocks_text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    GfDesign d;
    gfd_design_json(bd ? yyjson_doc_get_root(bd) : nullptr, fs, &d);
    if (bd) yyjson_doc_free(bd);
    yyjson_mut_doc* doc = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(doc);
    jset_str(doc, o, "type", "genfilter_view");
    jset_str(doc, o, "slot", slot);
    jset_num(doc, o, "fs", fs);
    jset_bool(doc, o, "output", live);
    jset_bool(doc, o, "ok", d.ok);
    jset_str(doc, o, "summary", d.summary);
    jset_int(doc, o, "sections", d.sections);
    jset_int(doc, o, "parallel", d.parallel);
    jset_int(doc, o, "taps", d.length);
    jset_num_or_null(doc, o, "delay_ms", d.delay_ms);  // null: not linear phase (plan Section 64)
    jset_bool(doc, o, "streaming_ok", d.streaming_ok);
    yyjson_mut_val* probs = yyjson_mut_arr(doc);
    for (const std::string& p : d.problems) yyjson_mut_arr_append(probs, yyjson_mut_strncpy(doc, p.data(), p.size()));
    jset_val(doc, o, "problems", probs);
    bool finite = true;
    if (gfd_active(d)) {
        GfPlots pl;
        gfd_plots(d, &pl);
        GfRoots rt;
        gfd_roots(d, &rt);
        // JSON without NaN or infinity (Python's allow_nan=False): the plots carry null for those, but a root's
        // natural frequency at z = 0 is infinite, and the Python gateway answers that design as refused
        for (const auto& r : rt.poles) finite = finite && std::isfinite(r[0]) && std::isfinite(r[1]);
        for (const auto& r : rt.zeros) finite = finite && std::isfinite(r[0]) && std::isfinite(r[1]);
        for (const GfBlockRoots& b : rt.blocks) {
            for (const GfRootGroup& g : b.poles) finite = finite && std::isfinite(g.f);
            for (const GfRootGroup& g : b.zeros) finite = finite && std::isfinite(g.f);
        }
        gfd_plots_into(doc, o, pl);
        jset_val(doc, o, "roots", gfd_roots_json(doc, rt));
    } else {
        GfPlots none;
        gfd_plots_into(doc, o, none);
        GfRoots rt{};
        jset_val(doc, o, "roots", gfd_roots_json(doc, rt));
    }
    if (!finite) {  // the refused view, as the Python gateway's except ValueError
        yyjson_mut_doc_free(doc);
        doc = yyjson_mut_doc_new(nullptr);
        o = yyjson_mut_obj(doc);
        jset_str(doc, o, "type", "genfilter_view");
        jset_str(doc, o, "slot", slot);
        jset_num(doc, o, "fs", fs);
        jset_bool(doc, o, "output", live);
        jset_bool(doc, o, "ok", false);
        jset_str(doc, o, "summary", "refused");
        jset_int(doc, o, "sections", 0);
        jset_int(doc, o, "parallel", 0);
        jset_int(doc, o, "taps", 0);
        jset_num(doc, o, "delay_ms", 0.0);
        jset_bool(doc, o, "streaming_ok", true);
        yyjson_mut_val* pr = yyjson_mut_arr(doc);
        yyjson_mut_arr_append(pr, yyjson_mut_str(doc, "Out of range float values are not JSON compliant: inf"));
        jset_val(doc, o, "problems", pr);
        GfPlots none;
        gfd_plots_into(doc, o, none);
        GfRoots rt{};
        jset_val(doc, o, "roots", gfd_roots_json(doc, rt));
    }
    std::string text = json_text(doc, o);
    yyjson_mut_doc_free(doc);
    gw_lock();
    send_to(page, text);
}

// As the input filter's previews: while one page's preview is computed, its newer request replaces the waiting one.
static void gf_send_view(PendingView req, int page) {
    auto it = g_views.find(page);
    if (it != g_views.end()) {
        it->second = req;
        return;
    }
    g_views[page] = PendingView{false, "", ""};
    PendingView cur = req;
    while (cur.has) {
        gf_build_view(cur, page);
        PendingView next = g_views[page];
        g_views[page] = PendingView{false, "", ""};
        cur = next;
    }
    g_views.erase(page);
}

// ---- the state ------------------------------------------------------------------------------------------------------------

static std::vector<std::string> input_slots() {  // the slots of the inputs' rows, input 1 first
    std::vector<std::string> out;
    for (int c = 0; c < kGenInputRows; ++c) out.push_back("source" + std::to_string(kGenInputSlot0 + c));
    return out;
}

static bool contains(const std::vector<std::string>& v, const std::string& s) {
    for (const std::string& x : v)
        if (x == s) return true;
    return false;
}

// Whether a slot has a filter: one the gateway applied, or one the engine reports (code 43) that the gateway does not
// know, such as one loaded before the gateway started.
bool genfilter_slot_filtered(const std::string& slot) {
    if (find_entry(slot) != nullptr) return true;
    int f = gfd_slot_index(slot);
    return g_bits_known && f >= 0 && (g_bits >> f & 1u);
}

// The rows shown, as slot names: the inputs' rows (the page draws those its input stream has, and any that plays), the
// tone generator, the rows added in their order, every other slot that plays or has a filter (so that nothing plays
// unseen), and the FRA stimulus last.
static std::vector<std::string> gen_rows() {
    std::vector<std::string> inputs = input_slots();
    std::vector<std::string> shown = inputs;
    shown.push_back("tone0");
    for (const std::string& s : g_added)
        if (s != "tone0" && s != "fra" && !contains(inputs, s)) shown.push_back(s);
    for (int i = 0; i < kGfdSlotCount; ++i) {
        std::string slot = kGfdSlotNames[i];
        GmSetting ms;
        if (!contains(shown, slot) && slot != "fra" &&
            (gen_slot_plays(slot.c_str()) || genfilter_slot_filtered(slot) || genmod_get(slot, &ms)))
            shown.push_back(slot);
    }
    shown.push_back("fra");
    return shown;
}

static yyjson_mut_val* str_list(yyjson_mut_doc* d, const std::vector<std::string>& v) {
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (const std::string& s : v) yyjson_mut_arr_append(a, yyjson_mut_strncpy(d, s.data(), s.size()));
    return a;
}

// The state's field "generator": the filters (Section 25.4: per slot with a filter its blocks and what they make, and
// the last reply per slot, also for a slot whose filter was refused or switched off) and the rows (Section 25.5).
void genfilter_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* g = yyjson_mut_obj(d);
    yyjson_mut_val* filters = yyjson_mut_obj(d);
    OutKey key = gf_output();
    for (int f = 0; f < kGfdSlotCount; ++f) {
        const GfEntry* e = find_entry(kGfdSlotNames[f]);
        if (e == nullptr) continue;
        const GfDesign& ds = e->design;
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_val(d, o, "blocks", gfd_blocks_json(d, e->blocks));
        jset_str(d, o, "summary", ds.summary);
        jset_int(d, o, "sections", ds.sections);
        jset_int(d, o, "parallel", ds.parallel);
        jset_int(d, o, "taps", ds.length);
        jset_num_or_null(d, o, "delay_ms", ds.delay_ms);
        jset_bool(d, o, "streaming_ok", ds.streaming_ok);
        jset_reply(d, o, "message", message_of(e->slot), "generator.filters." + e->slot + ".message");
        jset_bool(d, o, "loaded", e->key.valid && same_key(e->key, key));
        jset_num(d, o, "fs", ds.fs);
        if (g_bits_known)
            jset_bool(d, o, "in_engine", (g_bits >> f & 1u) != 0);
        else
            jset_null(d, o, "in_engine");
        jset_val(d, filters, kGfdSlotNames[f], o);
    }
    jset_val(d, g, "filters", filters);
    yyjson_mut_val* msgs = yyjson_mut_obj(d);
    for (const auto& e : g_messages)
        jset_reply(d, msgs, e.first.c_str(), e.second, "generator.filter_messages." + e.first);
    jset_val(d, g, "filter_messages", msgs);
    jset_val(d, g, "rows", str_list(d, gen_rows()));
    jset_val(d, g, "inputs", str_list(d, input_slots()));
    jset_val(d, g, "added", str_list(d, g_added));
    if (g_bits_known) {
        std::vector<std::string> slots;
        for (int f = 0; f < kGfdSlotCount; ++f)
            if (g_bits >> f & 1u) slots.push_back(kGfdSlotNames[f]);
        jset_val(d, g, "engine_slots", str_list(d, slots));
    } else {
        jset_null(d, g, "engine_slots");
    }
    genmod_state(d, g);  // generator.modulation and generator.modulation_messages (genmod.h)
    jset_val(d, m, "generator", g);
}

// ---- the rows (interfaces.md, Section 25.5) --------------------------------------------------------------------------------

// The first slot of a kind ("tone": tones 1 to 3, "source": sources 0 to 7) that no row shows, "" for none.
static std::string gen_free(bool tone) {
    std::vector<std::string> shown = gen_rows();
    for (int k = tone ? 1 : 0; k < (tone ? 4 : kGenSourceSlots); ++k) {
        std::string s = (tone ? "tone" : "source") + std::to_string(k);
        if (!contains(shown, s)) return s;
    }
    return "";
}

static int slot_number(const std::string& slot) { return slot.back() - '0'; }

// File playback's second row (plan Section 48.2): a source slot that no row shows (-1: none), and a row shown for one.
int genfilter_free_source_slot() {
    const std::string s = gen_free(false);
    return s.empty() ? -1 : slot_number(s);
}
void genfilter_show_source_row(int k) {
    const std::string s = "source" + std::to_string(k);
    if (!contains(g_added, s)) g_added.push_back(s);
    G->state_dirty = true;
}
static bool is_tone(const std::string& slot) { return slot.rfind("tone", 0) == 0; }

// Stop what plays in a tone or source slot; true when it no longer plays.
static bool gen_stop(const std::string& slot) {
    int k = slot_number(slot);
    if (is_tone(slot)) {
        if (gen_tone_data(k)->on) gen_extra_tone_set(k, true, false);
        return !gen_tone_data(k)->on;
    }
    GenSource* s = gen_source_data(k);
    if (s->on || (gen_source_playing() >> k & 1u)) {
        if (!gen_engine_present())
            s->on = false;
        else
            gen_source_set_on(k, false);
        s = gen_source_data(k);
        if (!s->on) gen_set_source_playing(gen_source_playing() & ~(1u << k));  // shown again by the next status
    }
    return !gen_slot_plays(slot.c_str());
}

static void gen_start(const std::string& slot) {
    int k = slot_number(slot);
    if (is_tone(slot))
        gen_extra_tone_set(k, true, true);
    else
        gen_source_set_on(k, true);
}

// A row's reply where the diagram shows replies: the tone's or the source's message.
static std::string gen_say(const std::string& slot, const std::string& text) {
    int k = slot_number(slot);
    if (is_tone(slot))
        gen_tone_data(k)->message = text;
    else if (slot.rfind("source", 0) == 0)
        gen_source_data(k)->message = text;
    return text;
}

struct RowReply {
    bool ok;
    bool has_from;
    yyjson_mut_val* from;  // in the reply's document
    yyjson_mut_val* slot;
    std::string message;
};

static bool is_slot_value(yyjson_val* v, std::string* slot) {
    if (v == nullptr || !yyjson_is_str(v)) return false;
    std::string s(yyjson_get_str(v), yyjson_get_len(v));
    if (gfd_slot_index(s) < 0) return false;
    *slot = s;
    return true;
}

// A dictionary lookup of a list or a dict raises TypeError in the Python gateway: the request is not understood.
static bool unhashable(yyjson_val* v, const Msg* m) {
    if (v != nullptr && (yyjson_is_arr(v) || yyjson_is_obj(v))) {
        gen_not_understood(mstr(m, "type", "page").c_str(), "TypeError",
                           std::string("unhashable type: '") + (yyjson_is_arr(v) ? "list" : "dict") + "'");
        return true;
    }
    return false;
}

static yyjson_mut_val* value_or_null(yyjson_mut_doc* d, yyjson_val* v) { return v ? jcopy_imm(d, v) : yyjson_mut_null(d); }

static RowReply gen_add(yyjson_mut_doc* d) {
    std::string slot = gen_free(true);
    if (slot.empty()) slot = gen_free(false);
    if (slot.empty()) return RowReply{false, false, nullptr, yyjson_mut_null(d), "every tone and source slot has a row"};
    g_added.push_back(slot);
    return RowReply{true, false, nullptr, yyjson_mut_strncpy(d, slot.data(), slot.size()), ""};
}

static RowReply gen_remove(yyjson_mut_doc* d, yyjson_val* sv) {
    std::string slot;
    if (!is_slot_value(sv, &slot) || slot == "tone0" || slot == "fra")
        return RowReply{false, false, nullptr, value_or_null(d, sv), "the tone generator and the FRA stimulus stay"};
    if (contains(input_slots(), slot))
        return RowReply{false, false, nullptr, value_or_null(d, sv), "an input's row stays; its On box switches it off"};
    bool stopped = gen_stop(slot);
    if (genfilter_slot_filtered(slot)) gf_off(slot);
    GmSetting ms;
    if (genmod_get(slot, &ms)) genmod_set(slot, nullptr);  // its modulation goes with the row (genmod.h)
    for (size_t i = 0; i < g_added.size(); ++i)
        if (g_added[i] == slot) {
            g_added.erase(g_added.begin() + i);
            break;
        }
    if (!stopped || genfilter_slot_filtered(slot)) {
        std::string why = !stopped ? "it still plays" : "its filter is still on";
        return RowReply{false, false, nullptr, value_or_null(d, sv),
                        gen_say(slot, "refused: " + why + ", so the row stays")};
    }
    return RowReply{true, false, nullptr, value_or_null(d, sv), ""};
}

static const char* const kConvertKinds[] = {"white", "pink", "wave", "dc", "sweep", "periodic", "multitone", "mls",
                                            "pass", "control", "table"};

// A row moved between a tone slot and a source slot in one step: the old slot stopped if it played, the settings that
// apply carried over (frequency, level, phase, outputs), the filter moved (applied to the new slot, switched off in the
// old), the new slot started if the old one played, and the row put in the old one's place. The old slot keeps its
// other settings for its next use. False (with the request reported) for a kind that is no kind.
static bool gen_convert(yyjson_mut_doc* d, yyjson_val* sv, yyjson_val* kv, const Msg* m, RowReply* out) {
    std::string slot;
    if (!is_slot_value(sv, &slot) || slot == "tone0" || slot == "fra" || contains(input_slots(), slot)) {
        *out = RowReply{false, true, value_or_null(d, sv), value_or_null(d, sv), "this row has no choice of kind"};
        return true;
    }
    if (unhashable(kv, m)) return false;
    std::string kind = kv != nullptr && yyjson_is_str(kv) ? std::string(yyjson_get_str(kv), yyjson_get_len(kv)) : "";
    bool known = kind == "sine";
    for (const char* k : kConvertKinds) known = known || (kv != nullptr && yyjson_is_str(kv) && kind == k);
    if (!known) {
        gen_not_understood(mstr(m, "type", "page").c_str(), "ValueError", "no kind " + gen_py_repr(kv));
        return false;
    }
    bool to_tone = kind == "sine";
    yyjson_mut_val* from = value_or_null(d, sv);
    if (is_tone(slot) == to_tone) {  // the slot already plays that kind of signal
        *out = RowReply{true, true, from, value_or_null(d, sv), ""};
        return true;
    }
    std::string nw = gen_free(to_tone);
    if (nw.empty()) {
        std::string what = to_tone ? "tone slot (tones 2 to 4)" : "source slot (sources 1 to 6)";  // 7, 8: the inputs'
        *out = RowReply{false, true, from, value_or_null(d, sv),
                        gen_say(slot, "refused: no free " + what + "; remove a row first")};
        return true;
    }
    bool was = gen_slot_plays(slot.c_str());
    if (was && !gen_stop(slot)) {
        *out = RowReply{false, true, from, value_or_null(d, sv),
                        gen_say(slot, "refused: it could not be stopped, so it was not moved")};
        return true;
    }
    int k = slot_number(slot), j = slot_number(nw);
    if (to_tone) {
        GenSource* s = gen_source_data(k);
        GenTone* tn = gen_tone_data(j);
        tn->freq_hz = s->freq;
        tn->dbfs = s->level_db;
        double ph = std::fmod(s->phase_deg, 360.0);
        if (ph != 0 && ph < 0) ph += 360.0;
        if (ph == 0) ph = 0.0;
        tn->phase_deg = ph;
        tn->channels = s->channels;
    } else {
        GenTone* tn = gen_tone_data(k);
        GenSource* s = gen_source_data(j);
        if (s->kind != kind) s->sub = kind == "white" ? 1 : 0;  // the kind's own sub-kind starts at its default
        s->kind = kind;
        s->freq = tn->freq_hz;
        s->level_db = tn->dbfs;
        s->phase_deg = tn->phase_deg;
        s->channels = tn->channels;
    }
    std::vector<std::string> notes;
    GfEntry* e = find_entry(slot);
    if (e != nullptr) {
        std::vector<GfBlock> blocks = e->blocks;
        std::string msg = gf_apply(nw, nullptr, &blocks);
        GfEntry* en = find_entry(nw);
        GfEntry* eo = find_entry(slot);
        if (en == nullptr || eo == nullptr || !gfd_blocks_equal(en->blocks, eo->blocks))
            notes.push_back("the filter was not moved (" + msg + ")");
        gf_off(slot);
    } else if (genfilter_slot_filtered(slot)) {  // a filter the gateway does not know cannot be moved: switched off
        gf_off(slot);
    }
    GmSetting ms;
    if (genmod_get(slot, &ms)) {  // the modulation moves with the row (genmod.h)
        std::string msg = genmod_set(nw, &ms);
        if (msg.rfind("refused", 0) == 0) notes.push_back("the modulation was not moved (" + msg + ")");
        genmod_set(slot, nullptr);
    }
    if (was) gen_start(nw);
    bool replaced = false;
    for (std::string& a : g_added)
        if (a == slot) {
            a = nw;
            replaced = true;
            break;
        }
    if (!replaced) g_added.push_back(nw);
    gen_say(slot, "");
    std::string text = join(notes, "; ");
    if (!text.empty()) gen_say(nw, text);
    *out = RowReply{true, true, from, yyjson_mut_strncpy(d, nw.data(), nw.size()), text};
    return true;
}

// The rows set exactly, for a preset (framework_plan.md, Section 86.14): the tone and source slots of `rows` become the
// rows added, in that order, and every other row that Remove could take is stopped, its filter switched off and
// dropped, as Remove does. The tone generator, the inputs' rows and the FRA stimulus stay whatever the list says. The
// reply's slot is the list of rows added; a name that is no slot, and a row that would not stop or keep its filter
// off, are named in its message, and ok is then false.
static RowReply gen_set_rows(yyjson_mut_doc* d, yyjson_val* rv) {
    if (rv == nullptr || !yyjson_is_arr(rv)) return RowReply{false, false, nullptr, yyjson_mut_null(d), "no list of rows"};
    const std::vector<std::string> inputs = input_slots();
    std::vector<std::string> want, problems;
    size_t i, n;
    yyjson_val* v;
    yyjson_arr_foreach(rv, i, n, v) {
        std::string s;
        if (!is_slot_value(v, &s)) {
            problems.push_back("no slot " + gen_py_repr(v));
            continue;
        }
        if (s == "tone0" || s == "fra" || contains(inputs, s) || contains(want, s)) continue;
        want.push_back(s);
    }
    for (const std::string& s : gen_rows()) {
        if (s == "tone0" || s == "fra" || contains(inputs, s) || contains(want, s)) continue;
        const bool stopped = gen_stop(s);
        if (genfilter_slot_filtered(s)) gf_off(s);
        GmSetting ms;
        if (genmod_get(s, &ms)) genmod_set(s, nullptr);
        if (!stopped) problems.push_back(s + " still plays");
        else if (genfilter_slot_filtered(s)) problems.push_back(s + "'s filter is still on");
    }
    g_added = want;
    return RowReply{problems.empty(), false, nullptr, str_list(d, want), join(problems, "; ")};
}

// Page message {type: "generator_rows", action: "add" | "remove" | "convert" | "set", slot, kind, rows}; the answer
// {type: "generator_rows_reply", action, ok, slot (the row's slot after the action), from, message} goes to that page
// alone, which then opens the new row's settings, and every page sees the rows in the state.
static void gen_rows_message(const Msg* m) {
    yyjson_val* av = mget(m, "action");
    std::string action = av != nullptr && yyjson_is_str(av) ? std::string(yyjson_get_str(av), yyjson_get_len(av)) : "";
    bool is_str = av != nullptr && yyjson_is_str(av);
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    RowReply reply;
    int page = m->page;
    if (is_str && action == "add") {
        reply = gen_add(d);
    } else if (is_str && action == "remove") {
        if (unhashable(mget(m, "slot"), m)) {
            yyjson_mut_doc_free(d);
            return;
        }
        reply = gen_remove(d, mget(m, "slot"));
    } else if (is_str && action == "convert") {
        if (unhashable(mget(m, "slot"), m) || !gen_convert(d, mget(m, "slot"), mget(m, "kind"), m, &reply)) {
            yyjson_mut_doc_free(d);
            return;
        }
    } else if (is_str && action == "set") {
        reply = gen_set_rows(d, mget(m, "rows"));
    } else {
        gen_not_understood(mstr(m, "type", "page").c_str(), "ValueError", "no generator_rows action " + gen_py_repr(av));
        yyjson_mut_doc_free(d);
        return;
    }
    G->state_dirty = true;
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "generator_rows_reply");
    jset_str(d, o, "action", action);
    jset_bool(d, o, "ok", reply.ok);
    if (reply.has_from) jset_val(d, o, "from", reply.from);
    jset_val(d, o, "slot", reply.slot);
    jset_str(d, o, "message", reply.message);
    std::string text = json_text(d, o);
    yyjson_mut_doc_free(d);
    send_to(page, text);
}

// Page message {type: "genfilter", slot, action: "preview" | "apply" | "off", blocks} (interfaces.md, Section 25.4). A
// preview is designed and answered to that page alone as genfilter_view; apply and off go to the engine, and every page
// learns the result from the state's field generator.filters.
static void genfilter_message(const Msg* m) {
    yyjson_val* sv = mget(m, "slot");
    if (unhashable(sv, m)) return;
    std::string slot;
    if (!is_slot_value(sv, &slot)) {
        gen_not_understood(mstr(m, "type", "page").c_str(), "ValueError", "no generator filter slot " + gen_py_repr(sv));
        return;
    }
    yyjson_val* av = mget(m, "action");
    std::string action = av != nullptr && yyjson_is_str(av) ? std::string(yyjson_get_str(av), yyjson_get_len(av)) : "";
    bool is_str = av != nullptr && yyjson_is_str(av);
    if (is_str && action == "preview") {  // a task of its own, so that the page's next preview can replace a waiting one
        PendingView req{true, slot, ""};
        yyjson_val* bv = mget(m, "blocks");
        if (bv != nullptr) {
            size_t len = 0;
            char* t = yyjson_val_write(bv, YYJSON_WRITE_ALLOW_INF_AND_NAN, &len);
            if (t != nullptr) {
                req.blocks.assign(t, len);
                std::free(t);
            }
        }
        int page = m->page;
        ++g_tasks;
        gw_spawn([req, page]() {
            gf_send_view(req, page);
            --g_tasks;
        });
    } else if (is_str && action == "apply") {
        gf_apply(slot, mget(m, "blocks"), nullptr);
    } else if (is_str && action == "off") {
        gf_off(slot);
    } else {
        gen_not_understood(mstr(m, "type", "page").c_str(), "ValueError", "no generator filter action " + gen_py_repr(av));
    }
}

// ---- the parts the core calls ----------------------------------------------------------------------------------------------

void genfilter_init() {
    genmod_init();
    g_gf.clear();
    g_messages.clear();
    g_key = OutKey{false, "", 0, 0};
    g_rate = 0.0;
    g_load = 0;
    g_busy = g_reloading = false;
    g_bits_known = false;
    g_bits = 0;
    g_views.clear();
    g_added.clear();
    yyjson_val* gen = state_default("generator");  // the rows added at start (none in the Python gateway)
    yyjson_val* added = gen ? yyjson_obj_get(gen, "added") : nullptr;
    if (added != nullptr && yyjson_is_arr(added)) {
        size_t i, n;
        yyjson_val* v;
        yyjson_arr_foreach(added, i, n, v) {
            if (yyjson_is_str(v)) g_added.push_back(yyjson_get_str(v));
        }
    }
}

bool genfilter_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "genfilter") == 0) {
        genfilter_message(m);
    } else if (std::strcmp(kind, "generator_rows") == 0) {
        gen_rows_message(m);
    } else {
        return genmod_handle(kind, m);  // "genmod" (genmod.h)
    }
    return true;
}

// The generator filters' part of _disconnect: they are kept here and loaded again into the next engine (interfaces.md,
// Section 25.4).
void genfilter_engine_lost() {
    genmod_engine_lost();
    g_key = OutKey{false, "", 0, 0};
    g_bits_known = false;
    g_bits = 0;
    for (GfEntry& e : g_gf) {
        e.key = OutKey{false, "", 0, 0};
        e.tried = OutKey{false, "", 0, 0};
    }
}

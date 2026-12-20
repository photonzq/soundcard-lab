# Adds the STI's levels settings to the presets' FRA section (plan Section 106.10): the builder writes
# sections.fra.sti, the loader sends one "sti" settings message and reports a refused value.
# Run with the clone's gateway/src/preset.cpp as the argument.
import sys

p = sys.argv[1]
s = open(p, encoding='utf-8').read()


def rep(old, new):
    global s
    n = s.count(old)
    assert n == 1, (n, old[:60])
    s = s.replace(old, new)


rep('''V sec_fra(D d, const State& st) {
''', '''// The STI's levels settings (plan Section 106.10): the sources, the curve's level, the typed levels and the measuring
// time. The measured levels are measurements and the recording's name is a file, which a saved preset leaves out
// (Table 201).
V sec_fra_sti(D d, const State& st) {
    yyjson_val* t = st("/sti");
    if (!t || !yyjson_is_obj(t)) return nullptr;
    V o = yyjson_mut_obj(d);
    keys(d, o, t, {"measure_s"});
    if (yyjson_val* sp = get(t, "speech"); sp && yyjson_is_obj(sp)) {
        V p = yyjson_mut_obj(d);
        keys(d, p, sp, {"source", "dba", "typed_db"});
        jset_val(d, o, "speech", p);
    }
    if (yyjson_val* np = get(t, "noise"); np && yyjson_is_obj(np)) {
        V p = yyjson_mut_obj(d);
        keys(d, p, np, {"source", "typed_db", "file_channel"});
        jset_val(d, o, "noise", p);
    }
    return has_fields(o) ? o : nullptr;
}

V sec_fra(D d, const State& st) {
''')

rep('''                   "order", "repeats", "trigger_level", "timeout_s", "tail_s", "align_s", "filtered", "gate"});
    return s;
}''', '''                   "order", "repeats", "trigger_level", "timeout_s", "tail_s", "align_s", "filtered", "gate"});
    if (V t = sec_fra_sti(d, st)) jset_val(d, s, "sti", t);
    return s;
}''')

rep('''                           "trigger_level", "timeout_s", "tail_s", "align_s", "filtered", "gate"});
        unknown("fra", get(x, "gate"), {"start_ms", "end_ms", "taper_ms", "at_peak"}, "gate");
        int set = 0;
''', '''                           "trigger_level", "timeout_s", "tail_s", "align_s", "filtered", "gate", "sti"});
        unknown("fra", get(x, "gate"), {"start_ms", "end_ms", "taper_ms", "at_peak"}, "gate");
        int set = 0;
        if (yyjson_val* t = get(x, "sti")) load_fra_sti(t, &set);
''')

old_skip = '''                skip("fra", "the FRA's settings skipped: " + why);
                return;'''
assert s.count(old_skip) == 2
s = s.replace(old_skip, '''                skip("fra", "the FRA's settings skipped: " + why);
                done("fra", set);
                return;''')

rep('''    void load_sweeps(yyjson_val* x) {
''', '''    // The STI's levels settings within the FRA's section (plan Section 106.10), as one "sti" settings message. A value
    // the gateway refuses is reported and the rest are set; a recording's name is a file, picked in the Levels dialog.
    void load_fra_sti(yyjson_val* t, int* set) {
        if (!yyjson_is_obj(t)) {
            skip("fra", "the STI's levels skipped: the field \\"sti\\" is not an object");
            return;
        }
        unknown("fra", t, {"measure_s", "speech", "noise"}, "sti");
        unknown("fra", get(t, "speech"), {"source", "dba", "typed_db"}, "sti.speech");
        unknown("fra", get(t, "noise"), {"source", "typed_db", "file_channel", "file"}, "sti.noise");
        if (get(get(t, "noise"), "file"))
            note("fra", "the STI's noise recording is a file, which a preset does not set; pick it in the Levels dialog");
        Out o("sti");
        jset_str(o.d, o.o, "action", "settings");
        keys(o.d, o.o, t, {"measure_s"});
        if (yyjson_val* sp = get(t, "speech"); sp && yyjson_is_obj(sp)) {
            V p = yyjson_mut_obj(o.d);
            keys(o.d, p, sp, {"source", "dba", "typed_db"});
            jset_val(o.d, o.o, "speech", p);
        }
        if (yyjson_val* np = get(t, "noise"); np && yyjson_is_obj(np)) {
            V p = yyjson_mut_obj(o.d);
            keys(o.d, p, np, {"source", "typed_db", "file_channel"});
            jset_val(o.d, o.o, "noise", p);
        }
        send(o.d, o.o);
        if (!sti_levels_message().empty())
            skip("fra", "the STI's levels: " + sti_levels_message() + "; the others were set");
        ++*set;
    }
    void load_sweeps(yyjson_val* x) {
''')

rep('''#include "server.h"
''', '''#include "server.h"
#include "sti_levels.h"
''')

open(p, 'w', encoding='utf-8', newline='\n').write(s)
print('ok')

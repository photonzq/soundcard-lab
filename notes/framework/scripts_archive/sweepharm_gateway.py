r"""gateway/src/fra.cpp: the harmonics from a synchronised sweep (interfaces.md, Section 13.3) computed once when the
impulse of a complete synchronised sweep arrives (sweep_harmonics.cpp), sent as `fra_harmonics` after its
`fra_impulse`, replayed after the impulse to a new subscriber of the `fra` view, and forgotten with the impulse. Each
replacement must occur exactly once. Argument: the repository root.

    python sweepharm_gateway.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "gateway" / "src" / "fra.cpp"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
REP = [
    ("""std::string g_gated_json;
""",
     """std::string g_gated_json;
std::string g_harmonics_json;  // fra_harmonics of the impulse kept, empty when it has none (Section 13.3)
"""),
    ("""            g_impulse = std::move(imp);
            g_has_impulse = true;
            g_gated_json.clear();
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            std::string msg = json_text(d, fra_impulse_json(d, g_impulse));
            yyjson_mut_doc_free(d);
            emit_view(msg);
        }""",
     """            g_impulse = std::move(imp);
            g_has_impulse = true;
            g_gated_json.clear();
            g_harmonics_json.clear();
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            std::string msg = json_text(d, fra_impulse_json(d, g_impulse));
            yyjson_mut_doc_free(d);
            emit_view(msg);
            // The harmonics of a synchronised sweep, once per run, after its impulse (interfaces.md, Section 13.3):
            // a few transforms of the windows, milliseconds.
            const SweepHarmonics harm = sweep_harmonics(g_impulse, g_impulse.has_unfilter ? &g_impulse.unfilter : nullptr);
            if (harm.ok) {
                yyjson_mut_doc* hd = yyjson_mut_doc_new(nullptr);
                g_harmonics_json = json_text(hd, sweep_harmonics_json(hd, harm));
                yyjson_mut_doc_free(hd);
                emit_view(g_harmonics_json);
            }
        }"""),
    ("""const std::string& fra_gated_json() { return g_gated_json; }
""",
     """const std::string& fra_gated_json() { return g_gated_json; }
const std::string& fra_harmonics_json() { return g_harmonics_json; }
"""),
]
for a, b in REP:
    if s.count(a) != 1:
        raise SystemExit(f"not found once: {a[:70]!r}")
    s = s.replace(a, b)
# every place that forgets the impulse forgets its harmonics too
old = """        g_has_impulse = false;
        g_impulse = FraImpulse{};
        g_gated_json.clear();"""
n = s.count(old)
if n < 1:
    raise SystemExit("no place forgets the impulse")
s = s.replace(old, old + "\n        g_harmonics_json.clear();")
old2 = """    g_has_impulse = false;
    g_impulse = FraImpulse{};
    g_gated_json.clear();"""
n2 = s.count(old2)
s = s.replace(old2, old2 + "\n    g_harmonics_json.clear();")
old3 = """        g_impulse = *imp;
        g_has_impulse = true;
        g_gated_json.clear();"""
if s.count(old3) != 1:
    raise SystemExit("fra_set_impulse_for_check not found once")
s = s.replace(old3, old3 + "\n        g_harmonics_json.clear();")
print(f"forget sites: {n} + {n2} + 1")
# the include
inc = '#include "generator.h"\n'
if s.count(inc) != 1:
    raise SystemExit("generator.h include not found once")
s = s.replace(inc, inc + '#include "sweep_harmonics.h"\n')
# the replay to a new subscriber, after the impulse
rep = """        emit_page(page, msg);
    }
}
"""
if s.count(rep) != 1:
    raise SystemExit("fra_views_added's impulse replay not found once")
s = s.replace(rep, """        emit_page(page, msg);
        if (!g_harmonics_json.empty()) emit_page(page, g_harmonics_json);
    }
}
""")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", p)

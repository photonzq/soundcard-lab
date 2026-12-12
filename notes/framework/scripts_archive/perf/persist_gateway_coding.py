"""gateway/src/main_page.cpp: the persistence picture zero-run coded before it is sent (send_persist), flag FLAG_ZERO_RUNS = 256, uncoded when the coding is longer; the coding buffer kept between pictures.

    python persist_gateway_coding.py gateway/src/main_page.cpp"""
import sys
from pathlib import Path
p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
old_enum = 'enum { FLAG_MINMAX = 1, FLAG_CROSS = 2 };  // FLAG_CROSS, spectrum: the last row is the cross-spectrum of the pair\n'
new_enum = ('enum { FLAG_MINMAX = 1, FLAG_CROSS = 2 };  // FLAG_CROSS, spectrum: the last row is the cross-spectrum of the pair\n'
            '// A persistence picture whose bytes are zero-run coded (zero_runs.h; interfaces.md, Section 24.5); a bit above the\n'
            '// engine\'s result flags, which the picture\'s message carries as they are.\n'
            'constexpr uint32_t FLAG_ZERO_RUNS = 1u << 8;\n')
assert s.count(old_enum) == 1
s = s.replace(old_enum, new_enum)
old = '''    const uint32_t w = info.width, h = info.height;
    std::string data = bin_header(KIND_PERSIST, g_scratch.h.channels, w * h, g_scratch.h.flags, g_scratch.h.x0,
                                  g_scratch.h.dx);
    // after the header: width, height, generation, flags, traces counted, the page's number for the settings
    bin_append_u32(&data, w);
    bin_append_u32(&data, h);
    bin_append_u32(&data, info.generation);
    bin_append_u32(&data, info.flags);
    bin_append_f64(&data, static_cast<double>(info.records));
    bin_append_f64(&data, jnum(c, "seq", 0.0));
    data.append(reinterpret_cast<const char*>(g_scratch.values.data()), g_scratch.values.size());
    gw_send_frame(V_PERSIST, data);
'''
new = '''    const uint32_t w = info.width, h = info.height;
    // The bytes zero-run coded, unless the coding would be longer (a picture lit almost everywhere): one pass, once
    // per picture for every page.
    const size_t n = std::min(g_scratch.values.size(), static_cast<size_t>(g_scratch.h.channels) * w * h);
    g_coded.clear();
    zero_runs_append(&g_coded, g_scratch.values.data(), n);
    const bool coded = g_coded.size() < n;
    std::string data = bin_header(KIND_PERSIST, g_scratch.h.channels, w * h,
                                  g_scratch.h.flags | (coded ? FLAG_ZERO_RUNS : 0u), g_scratch.h.x0, g_scratch.h.dx);
    // after the header: width, height, generation, flags, traces counted, the page's number for the settings
    bin_append_u32(&data, w);
    bin_append_u32(&data, h);
    bin_append_u32(&data, info.generation);
    bin_append_u32(&data, info.flags);
    bin_append_f64(&data, static_cast<double>(info.records));
    bin_append_f64(&data, jnum(c, "seq", 0.0));
    if (coded)
        data.append(g_coded);
    else
        data.append(reinterpret_cast<const char*>(g_scratch.values.data()), n);
    gw_send_frame(V_PERSIST, data);
'''
assert s.count(old) == 1
s = s.replace(old, new)
old_decl = 'static Result g_scope_res, g_spec_res, g_scratch;\n'
new_decl = 'static Result g_scope_res, g_spec_res, g_scratch;\nstatic std::string g_coded;  // the latest persistence picture\'s zero-run coding, its buffer kept between pictures\n'
assert s.count(old_decl) == 1
s = s.replace(old_decl, new_decl)
old_inc = '#include "persistence.h"\n'
assert s.count(old_inc) == 1
s = s.replace(old_inc, old_inc + '#include "zero_runs.h"\n')
p.write_text(s, encoding="utf-8")
print("ok")

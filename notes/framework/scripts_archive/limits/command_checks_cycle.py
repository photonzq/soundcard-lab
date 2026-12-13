"""The cycle-mode check in command_checks.cpp after the cycle table lost its 4096-sample cap (plan Section 57): a table
of 2 samples is refused ("cycle table: at least 3 samples"), one of 5000 samples is built, and its source is released.
Run once from the repository's root."""
from pathlib import Path

p = Path("notes/framework/scripts_archive/engine_diagnostics/command_checks.cpp")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
a = '''        std::vector<float> big(5000, 0.1f);
        r.table_data = big.data();
        r.table_len = static_cast<uint32_t>(big.size());
        check("SRK_TABLE cycle > 4096 samples refused (1 = yes)",
              !gen_commands_build(&staging, &r, R, &s, &info, &why) && said(why, "cycle table: 3 to 4096 samples"), 1, 0);'''
b = '''        std::vector<float> two(2, 0.1f);
        r.table_data = two.data();
        r.table_len = 2;
        check("SRK_TABLE cycle of 2 samples refused (1 = yes)",
              !gen_commands_build(&staging, &r, R, &s, &info, &why) && said(why, "cycle table: at least 3 samples"), 1, 0);
        std::vector<float> big(5000, 0.1f);  // any length now (plan Section 57); each frame sums at most 2047 harmonics
        r.table_data = big.data();
        r.table_len = static_cast<uint32_t>(big.size());
        {
            Source t = {};
            check("SRK_TABLE cycle of 5000 samples built (1 = yes)", gen_commands_build(&staging, &r, R, &t, &info, &why),
                  1, 0);
            check("  its harmonics kept, (5000 - 1) / 2", static_cast<double>(t.n_coef), 2499, 0);
            gen_source_release(&t);
        }'''
assert s.count(a) == 1
s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", p)

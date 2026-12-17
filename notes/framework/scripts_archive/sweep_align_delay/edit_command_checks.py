"""engine/diagnostics/command_checks.cpp: code 97's bit 21 (framework_plan.md, Section 89.7). Bit 21 was "input
selector 2", refused; it now asks for the FRA's delay kept in place of Delta, so the refusal of an unknown input moves
to bit 22 (input selector 4). New checks: with a wrong Delta (1234 frames) and the delay kept 0, a request with bit 21
reads the tone's phase as with Delta 0 and records 0 as its delta, one without it records 1234; with no delay kept a
request with bit 21 and a reference tone is refused. Two more accepted requests: the count at the end goes from 5 to
7. Run from the repository's root."""
import pathlib

p = pathlib.Path("engine/diagnostics/command_checks.cpp")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"expected one {old[:70]!r}, found {n}")
    s = s.replace(old, new)


rep('''        {"input selector 2", 1000.0, 0, first, n, 1 + 2 * 1048576, -1, "unknown input"},''',
    '''        {"input selector 4 (bit 22; bit 21 asks for the delay kept)", 1000.0, 0, first, n, 1 + 4 * 1048576, -1,
         "unknown input"},
        {"the delay kept asked for, none kept, tone 0", 1000.0, 0, first, n, 1 + 2097152, 0,
         "no delay kept: align first"},''')
rep('''    // Refusals: result code 3 and the reason, and nothing published.
    const uint64_t before = results_control(res.p, kHarmonicsSlot)->published.load();''',
    '''    // The FRA's delay kept in place of Delta (bit 21; framework_plan.md, Section 89.7): with Delta wrong by 1234 frames
    // and the delay kept 0 (the recording's own), a request with bit 21 reads the tone's phase as recorded and records
    // the delay it used; one without it uses Delta.
    s.delta = 1234.0;
    s.kept_delta = 0.0;
    request(1000.0, 0, first, n, 1 + 2097152, 0, &code);
    check("bit 21, the delay kept: accepted (result code)", code, 0, 0);
    read_slot();
    check("bit 21: theta_1 of input 0 against the tone, by the delay kept 0 (rad)",
          std::remainder(v[HC_HARMONIC + 1], 2.0 * kPiD), 0.0, 1e-6);
    check("bit 21: info's delta, the delay kept (frames)", info.delta, 0.0, 0);
    request(1000.0, 0, first, n, 1, 0, &code);
    read_slot();
    check("without bit 21: info's delta, Delta (frames)", info.delta, 1234.0, 0);
    check("without bit 21: theta_1 turned by Delta's 1234 frames at 1 kHz (rad)",
          std::remainder(v[HC_HARMONIC + 1] - 2.0 * kPiD * 1000.0 * 1234.0 / fs, 2.0 * kPiD), 0.0, 1e-6);
    s.delta = 0.0;
    s.kept_delta = std::numeric_limits<double>::quiet_NaN();

    // Refusals: result code 3 and the reason, and nothing published.
    const uint64_t before = results_control(res.p, kHarmonicsSlot)->published.load();''')
rep('''    check("refusals take no request number", static_cast<double>(requests), 5, 0);''',
    '''    check("refusals take no request number", static_cast<double>(requests), 7, 0);''')
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(p, "edited")

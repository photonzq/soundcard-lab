import sys
p = sys.argv[1]
s = open(p, encoding='utf-8', newline='').read()
def rep(old, new, count=1):
    global s
    if "\r\n" in s: old, new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count} of {old[:60]!r}, found {n}")
    s = s.replace(old, new)
rep("""    if (!(cfg.level_dbfs <= 20.0 * std::log10(limit))) return fit("Stimulus above the level limit.");""",
"""    // An rms asked for by an impulse method is checked against the limit by its peak (prepare_sweep).
    if (!(cfg.swept && cfg.level_rms) && !(cfg.level_dbfs <= 20.0 * std::log10(limit)))
        return fit("Stimulus above the level limit.");""")
rep("""    const char* why = swept ? prepare_sweep(cfg, staging, input, output, search, amplitude, sweep)""",
"""    const char* why = swept ? prepare_sweep(cfg, staging, input, output, search, amplitude, limit, sweep)""")
rep("""    if (swept && cfg.reference < 0 && filtered &&
        !fra_excitation_reference(staging.src[0], fs, sweep.frames, run.excitation))""",
"""    // A periodic run needs one whole period after the lead-in: the reference renders two.
    if (swept && cfg.reference < 0 && filtered &&
        !fra_excitation_reference(staging.src[0], fs, sweep.period ? 2ull * sweep.period : sweep.frames,
                                  run.excitation))""")
rep("""    run.impulse_info = {run.id, cfg.level_dbfs, cfg.low_hz, cfg.high_hz, static_cast<double>(sweep.frames) / fs,
                        static_cast<double>(sweep.tail) / fs, 0, 0, static_cast<uint32_t>(cfg.output),
                        static_cast<uint32_t>(cfg.response), static_cast<int32_t>(cfg.reference), cfg.excitation};""",
"""    run.impulse_info = {run.id, sweep.peak_dbfs, cfg.low_hz, cfg.high_hz, static_cast<double>(sweep.frames) / fs,
                        static_cast<double>(sweep.tail) / fs, 0, 0, static_cast<uint32_t>(cfg.output),
                        static_cast<uint32_t>(cfg.response), static_cast<int32_t>(cfg.reference), cfg.excitation,
                        sweep.rms_dbfs, sweep.periods, cfg.level_rms ? 1u : 0u};""")
rep("""    run.total = swept ? 3 : steps.steps.n;""",
"""    // a periodic run counts the periods averaged, then the analysis; a sweep its three stages
    run.total = swept ? (sweep.periods ? sweep.periods + 1 : 3) : steps.steps.n;""")
rep("""                if (swept) run_sweep(run, sweep, queue, input, output, counters, capture_start, search, underruns, limited);""",
"""                if (swept && sweep.periods)
                    run_periodic(run, sweep, queue, input, output, counters, capture_start, search, underruns, limited);
                else if (swept)
                    run_sweep(run, sweep, queue, input, output, counters, capture_start, search, underruns, limited);""")
rep("""    run.impulse_info = {run.id, 0.0, cfg.low_hz, cfg.high_hz, 0.0, cfg.tail_s, 0, 0, 0,
                        static_cast<uint32_t>(cfg.response), static_cast<int32_t>(cfg.reference), 6};""",
"""    run.impulse_info = {run.id, 0.0, cfg.low_hz, cfg.high_hz, 0.0, cfg.tail_s, 0, 0, 0,
                        static_cast<uint32_t>(cfg.response), static_cast<int32_t>(cfg.reference), 6,
                        std::numeric_limits<double>::quiet_NaN(), 0, 0};""")
open(p, 'w', encoding='utf-8', newline='').write(s)
print("ok")

# The multitone's standard signals as built (plan Section 123) in notes/framework/interfaces.md (the engine's code 40,
# the level limit, the source message and the level words) and in preset_file_format.md (Table 9's fields). Run from
# the repository root.
import pathlib

edits = {
    "notes/framework/interfaces.md": [
        ("Amplitudes above the output's level limit are held at the limit, and the reply says so; for code 40 this applies to\n"
         "the peak amplitude, the rms value of a noise and the value of DC alike, and to each multitone tone.\n",
         "Amplitudes above the output's level limit are held at the limit, and the reply says so; for code 40 this applies to\n"
         "the peak amplitude, the rms value of a noise and the value of DC alike, and for a multitone to the peak of its tones'\n"
         "sum, the sum of their amplitudes, which is held there with every tone scaled alike (`gen_hold_multitone`,\n"
         "framework_plan.md, Section 123; an excess under 1e-3 of the limit, the gateway's rounding, held without a word).\n"
         "A multitone's `results[1]` is that sum as played.\n"),
        ("the tones in `text` as pairs \"frequency amplitude\" separated by spaces, for example `700 0.1 2100 0.1`; "
         "`args[5]` ramp |",
         "the tones in `text` as pairs \"frequency amplitude\" separated by spaces, for example `700 0.1 2100 0.1`, at most "
         "63 characters: the gateway writes each frequency to 8 significant digits and each amplitude to 6, or 5 or 4 "
         "where four tones need it (framework_plan.md, Section 123); `args[1]` is not used; `args[5]` ramp |"),
        ("`level_db` (dBFS: a peak amplitude for the wave, the sweep, the multitone's tones and the sequence; an rms value "
         "referred to a full-scale sine, $\\sigma = 10^{L/20}/\\sqrt{2}$, for the noises)",
         "`level_db` (dBFS: a peak amplitude for the wave, the sweep and the sequence, and for the multitone the peak of its "
         "tones' sum, which the pages divide among the tones (framework_plan.md, Section 123); an rms value referred to a "
         "full-scale sine, $\\sigma = 10^{L/20}/\\sqrt{2}$, for the noises)"),
        ("`tones` (up to four pairs [frequency, level in dBFS]), `channels`",
         "`tones` (up to four pairs [frequency, level in dBFS], each tone at its own level), `signal` (a multitone's "
         "standard signal: `smpte`, `din`, `din70`, `ccif`, `ccif13`, `aes17md`, `aes17dfd`, `borberly`, `cordell` or "
         "`klingelnberg`, the key of the pages' Signal list; empty or absent for a custom one; `tones` sent without "
         "`signal` clear it; the state carries it only while it is set), `channels`"),
        ("peak per tone\" for a multitone). Joined summaries",
         "peak of the sum\" for a multitone). Joined summaries"),
    ],
    "notes/framework/preset_file_format.md": [
        ("`multitone`: `tones` (up to four `[Hz, dBFS]` pairs), `period`;",
         "`multitone`: `tones` (up to four `[Hz, dBFS]` pairs, each tone at its own level), `period`, `signal` (the "
         "standard signal its tones came from, `\"smpte\"`, `\"din\"`, `\"din70\"`, `\"ccif\"`, `\"ccif13\"`, "
         "`\"aes17md\"`, `\"aes17dfd\"`, `\"borberly\"`, `\"cordell\"` or `\"klingelnberg\"`, framework_plan.md, Section "
         "123; absent for a custom multitone);"),
        ("| `level_db`, `ramp_ms`, `phase_deg` | The level in dBFS (peak, or rms referred to a full-scale sine for the "
         "noises), the ramp in ms, the phase in degrees |",
         "| `level_db`, `ramp_ms`, `phase_deg` | The level in dBFS (peak, the peak of the tones' sum for a multitone, or "
         "rms referred to a full-scale sine for the noises), the ramp in ms, the phase in degrees |"),
    ],
}
for name, pairs in edits.items():
    p = pathlib.Path(name)
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{name}: expected one match, found {n}: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(name, "written")

# After the first Linux run the frequencies went back to six significant digits, as before (gen_check's reference text
# rounds 1234.5678 Hz to 1234.57): the code 40 row of interfaces.md was changed with generator.cpp and gen_check.cpp
# by a short replacement, "8 significant digits" becoming "6 significant digits".
# The sentence of interfaces.md Section 8.3 that now ends "peak of the sum" for a multitone was rewrapped by hand to keep
# its lines within 120 characters ("Source 3:" moved to the next line).
# and "plain-text" moved to the line after, for the same reason.

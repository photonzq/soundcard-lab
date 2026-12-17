"""The Sweeps page's dwell per step (framework_plan.md, Section 90, Eq. 338) made checkable, and the lowest tone made
right where the frequency swept lies below a modulation method's fixed tone:
- gateway/src/sweep_calc.h, .cpp: sweep_step_dwell_s(stimulus, dwell_s, f, fs), the longer of the Dwell and 16 periods
  of the step's lowest tone, the lower of sweep_twin_tones' pair (for SMPTE, DIN and AES17 the method's tone, or the
  frequency swept where that is lower; for CCIF the frequency swept);
- gateway/src/sweeper.cpp: step_dwell_frames uses it, and lowest_tone goes;
- gateway/checks/sweep_check.cpp: checks of it for a tone and each twin-tone kind;
- frontend/web/sweeps.js: lowestTone the lower of the method's tone and the frequency swept, as the gateway takes it;
- frontend/checks/sweeps_page_check.js: SMPTE from 10 Hz, whose 10 Hz step dwells 16 of its own periods;
- framework_plan.md 90.3 and interfaces.md: the lowest tone so worded.
Usage: python edit_sweep_dwell_helper.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: {s.count(old)} occurrences of {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, "edited;", "CRLF" if crlf else "LF")


edit("gateway/src/sweep_calc.h", [
    ("""// The rms of a step's stimulus in FS: a tone's peak over sqrt 2; two tones' sqrt((a1^2 + a2^2) / 2).
double sweep_stimulus_rms(int stimulus, double level_dbfs, double freq_hz, double fs);
""",
     """// The rms of a step's stimulus in FS: a tone's peak over sqrt 2; two tones' sqrt((a1^2 + a2^2) / 2).
double sweep_stimulus_rms(int stimulus, double level_dbfs, double freq_hz, double fs);
// A step's dwell in seconds (framework_plan.md, Section 90, Eq. 338): the longer of the Dwell and 16 periods of the
// step's lowest tone, the tone itself or the lower of the two sweep_twin_tones gives (for SMPTE, DIN and AES17 the
// method's tone, or the frequency swept where that is lower; for CCIF the frequency swept).
double sweep_step_dwell_s(int stimulus, double dwell_s, double freq_hz, double fs);
"""),
])

edit("gateway/src/sweep_calc.cpp", [
    ("""    s += ta[1] * ta[1];
    return std::sqrt(s / 2.0);
}
""",
     """    s += ta[1] * ta[1];
    return std::sqrt(s / 2.0);
}

double sweep_step_dwell_s(int stimulus, double dwell_s, double freq_hz, double fs) {
    double lowest = freq_hz;
    if (stimulus != STIM_TONE) {
        double tf[2], ta[2];
        sweep_twin_tones(stimulus, freq_hz, 0.0, fs, tf, ta);
        lowest = std::min(tf[0], tf[1]);
    }
    return std::max(dwell_s, 16.0 / lowest);
}
"""),
])

edit("gateway/src/sweeper.cpp", [
    ("""// The lowest tone a step at frequency f plays: f itself, or the lower of a twin tone's pair (sweep_twin_tones: 60, 250
// and 41 Hz for SMPTE, DIN and AES17, f for CCIF).
static double lowest_tone(const SweepPlan& plan, double f) {
    if (plan.stimulus == STIM_TONE) return f;
    double tones[2], amp[2];
    sweep_twin_tones(plan.stimulus, f, 0.0, plan.sample_rate, tones, amp);
    return std::min(tones[0], tones[1]);
}

// A step's dwell in frames (framework_plan.md, Section 90, Eq. 338): the longer of the Dwell and 16 periods of the
// step's lowest tone.
static int64_t step_dwell_frames(const SweepPlan& plan, double f) {
    const double seconds = std::max(plan.dwell_s, 16.0 / lowest_tone(plan, f));
    return static_cast<int64_t>(round_half_even(seconds * plan.sample_rate));
}
""",
     """// A step's dwell in frames (framework_plan.md, Section 90, Eq. 338): the longer of the Dwell and 16 periods of the
// step's lowest tone (sweep_step_dwell_s).
static int64_t step_dwell_frames(const SweepPlan& plan, double f) {
    const double seconds = sweep_step_dwell_s(plan.stimulus, plan.dwell_s, f, plan.sample_rate);
    return static_cast<int64_t>(round_half_even(seconds * plan.sample_rate));
}
"""),
])

edit("gateway/checks/sweep_check.cpp", [
    ("""                check_num("twin_tones " + stim + " a1", ta[1], yyjson_get_num(yyjson_arr_get(yyjson_arr_get(rt, 1), 1)), 1e-15);
            }
        }
    }
""",
     """                check_num("twin_tones " + stim + " a1", ta[1], yyjson_get_num(yyjson_arr_get(yyjson_arr_get(rt, 1), 1)), 1e-15);
            }
        }
    }

    // step_dwell_s (framework_plan.md, Section 90, Eq. 338): the longer of the Dwell and 16 periods of the step's
    // lowest tone; a twin tone's references use the tone locked to its bin (at most 1 Hz from the method's)
    {
        const double fs = 48000.0;
        const int64_t per = sweep_twin_period(fs);
        const auto locked = [&](double f) { return sweep_bin_lock(f, fs, per); };
        check_num("step_dwell_s: a tone at 1 kHz, Dwell 0.5 s, dwells the Dwell (s)",
                  sweep_step_dwell_s(STIM_TONE, 0.5, 1000.0, fs), 0.5, 0.0);
        check_num("step_dwell_s: a tone at 20 Hz, Dwell 0.5 s, dwells 16 periods (s)",
                  sweep_step_dwell_s(STIM_TONE, 0.5, 20.0, fs), 0.8, 1e-15);
        check_num("step_dwell_s: a tone at 5 Hz, Dwell 0.5 s (refused before, 2.5 periods), dwells 16 periods (s)",
                  sweep_step_dwell_s(STIM_TONE, 0.5, 5.0, fs), 3.2, 1e-15);
        check_num("step_dwell_s: SMPTE at 1 kHz, Dwell 0.1 s, dwells 16 periods of its 60 Hz tone (s)",
                  sweep_step_dwell_s(STIM_SMPTE, 0.1, 1000.0, fs), 16.0 / locked(60.0), 1e-15);
        check_num("step_dwell_s: SMPTE swept at 30 Hz, below its 60 Hz tone, dwells 16 periods of 30 Hz (s)",
                  sweep_step_dwell_s(STIM_SMPTE, 0.1, 30.0, fs), 16.0 / locked(30.0), 1e-15);
        check_num("step_dwell_s: DIN at 8 kHz, Dwell 0.1 s, dwells the Dwell (16 periods of 250 Hz: 64 ms) (s)",
                  sweep_step_dwell_s(STIM_DIN, 0.1, 8000.0, fs), 0.1, 0.0);
        check_num("step_dwell_s: DIN at 8 kHz, Dwell 0.05 s, dwells 16 periods of its 250 Hz tone (s)",
                  sweep_step_dwell_s(STIM_DIN, 0.05, 8000.0, fs), 16.0 / locked(250.0), 1e-15);
        check_num("step_dwell_s: AES17 at 1 kHz, Dwell 0.1 s, dwells 16 periods of its 41 Hz tone (s)",
                  sweep_step_dwell_s(STIM_AES17, 0.1, 1000.0, fs), 16.0 / locked(41.0), 1e-15);
        check_num("step_dwell_s: CCIF at 20 Hz (20 Hz and 1020 Hz), Dwell 0.5 s, dwells 16 periods of 20 Hz (s)",
                  sweep_step_dwell_s(STIM_CCIF, 0.5, 20.0, fs), 16.0 / locked(20.0), 1e-15);
    }
"""),
])

edit("frontend/web/sweeps.js", [
    ("""const lowestTone = f => TWIN_LOW_HZ[$("sw-stimulus").value] ?? f;
""",
     """const lowestTone = f => Math.min(TWIN_LOW_HZ[$("sw-stimulus").value] ?? f, f);  // the lower of the pair, as the gateway
"""),
])

edit("frontend/checks/sweeps_page_check.js", [
    ("""yes(`  from 10 Hz the 10 Hz step dwells 16 periods, 1.6 s ("${P.byId("sw-steps").textContent}")`,
    P.byId("sw-steps").textContent === "31 levels × 3 frequencies: 93 steps, about 1.9 min");
""",
     """yes(`  from 10 Hz the 10 Hz step dwells 16 periods, 1.6 s ("${P.byId("sw-steps").textContent}")`,
    P.byId("sw-steps").textContent === "31 levels × 3 frequencies: 93 steps, about 1.9 min");
// SMPTE swept from 10 Hz: the 10 Hz step's lowest tone is the frequency swept, not the 60 Hz tone (with 60 Hz it
// would dwell 0.5 s, about 78 s in all)
P.set("sw-stimulus", "smpte");
P.set("sw-fstart", "10");
P.set("sw-fstop", "1000");
yes(`  SMPTE from 10 Hz: the 10 Hz step dwells 16 periods of 10 Hz ("${P.byId("sw-steps").textContent}")`,
    P.byId("sw-steps").textContent === "31 levels × 3 frequencies: 93 steps, about 1.9 min");
P.set("sw-stimulus", "tone");
"""),
])

edit("notes/framework/framework_plan.md", [
    ("""with $f_{\\mathrm{low},k}$ the lowest tone of step $k$: the tone itself, or of a twin tone the lower of the pair, 60 Hz
for SMPTE, 250 Hz for DIN and 41 Hz for AES17 whatever the frequency swept, and the frequency swept itself for CCIF,
whose pair is $f$ and $f + 1$ kHz (`sweep_twin_tones`, Table 66).""",
     """with $f_{\\mathrm{low},k}$ the lowest tone of step $k$: the tone itself, or of a twin tone the lower of the pair: for
SMPTE, DIN and AES17 the method's own tone, 60, 250 and 41 Hz, or the frequency swept where that is lower, and for
CCIF, whose pair is $f$ and $f + 1$ kHz, the frequency swept (`sweep_twin_tones`, Table 66)."""),
])

edit("notes/framework/interfaces.md", [
    ("""lowest tone, whichever is longer (plan Eq. 338): the tone itself, 60 Hz for SMPTE, 250 Hz for DIN and 41 Hz for
AES17, and the frequency swept for CCIF, whose pair is $f$ and $f + 1$ kHz. The input ring must hold the longest
step.""",
     """lowest tone, whichever is longer (plan Eq. 338): the tone itself, or the lower of a twin tone's pair (60 Hz for
SMPTE, 250 Hz for DIN and 41 Hz for AES17, or the frequency swept where that is lower; the frequency swept for CCIF,
whose pair is $f$ and $f + 1$ kHz). The input ring must hold the longest step."""),
])

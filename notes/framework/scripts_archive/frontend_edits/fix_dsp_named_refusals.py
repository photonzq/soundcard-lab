"""dsp_checks.cpp: check_named_refusals, the problem functions of the lock-in, the PLL, the fast demodulators and the
controller name the setting at fault, and the setters refuse exactly when they give a reason. Argument: the file."""
import sys

path = sys.argv[1]
s = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"

FN = r'''// Refusals that name the setting (usability review, Section 2): each problem function gives the reason its setter
// refuses, and null exactly when the setter accepts.
static bool says(const char* why, const char* part) { return why != nullptr && std::strstr(why, part) != nullptr; }

static void check_named_refusals() {
    std::printf("refusals that name the setting\n");
    LockinBank k;
    lockin_init(&k, kFs, 2);
    DemodConfig c = demod_defaults();
    c.ref = REF_OSCILLATOR;
    c.freq = 1000.0;
    check("demodulator: valid settings give no reason (1 = none)", lockin_demod_problem(&k, 0, &c) ? 0.0 : 1.0, 1.0, 0.0);
    DemodConfig bad = c;
    bad.a = 5;
    check("demodulator: channel A named (1 = yes)", says(lockin_demod_problem(&k, 0, &bad), "channel A") ? 1.0 : 0.0, 1.0, 0.0);
    check("demodulator: and the setter refuses it (1 = refused)", lockin_set_demod(&k, 0, &bad, nullptr, nullptr) ? 0.0 : 1.0,
          1.0, 0.0);
    bad = c;
    bad.tau = 0.0;
    check("demodulator: the time constant named (1 = yes)", says(lockin_demod_problem(&k, 0, &bad), "time constant") ? 1.0 : 0.0,
          1.0, 0.0);
    bad = c;
    bad.ratio_to = 0;
    check("demodulator: a ratio to itself named (1 = yes)", says(lockin_demod_problem(&k, 0, &bad), "itself") ? 1.0 : 0.0, 1.0,
          0.0);
    PllConfig pc = {};
    pc.channel = 0;
    pc.bandwidth = 0.0;
    check("PLL: the loop bandwidth named (1 = yes)", says(lockin_pll_problem(&k, 0, &pc), "bandwidth") ? 1.0 : 0.0, 1.0, 0.0);
    lockin_free(&k);

    FastLockin* f = new FastLockin;
    RefHistory refs[kMaxTones] = {};
    fast_init(f, kFs, refs);
    FastConfig fc = {true, 0, FAST_OSCILLATOR, 0, 30000.0, 1, 0.0, 1, 0.005};
    check("fast demodulator: an oscillator above half the sample rate named (1 = yes)",
          says(fast_problem(f, 0, &fc), "half the sample rate") ? 1.0 : 0.0, 1.0, 0.0);
    check("fast demodulator: and the setter refuses it (1 = refused)", fast_set(f, 0, &fc) ? 0.0 : 1.0, 1.0, 0.0);
    fc.freq = 1000.0;
    check("fast demodulator: valid settings give no reason (1 = none)", fast_problem(f, 0, &fc) ? 0.0 : 1.0, 1.0, 0.0);

    GenCommandQueue* q = new GenCommandQueue;
    gen_commands_init(q, 0);
    Controller* ctl = new Controller;
    ctl_init(ctl, kFs, f, q);
    CtlConfig cc = {true, 0, CTL_R, ACT_AMPLITUDE, 0, 0.01, 0.0, 1.0, 0.0, 1.5, 0.0};
    check("controller: an amplitude limit above 1 FS peak named (1 = yes)",
          says(ctl_problem(ctl, &cc), "0 to 1 FS peak") ? 1.0 : 0.0, 1.0, 0.0);
    cc.out_max = 0.5;
    cc.out_min = 0.6;
    check("controller: a minimum above the maximum named (1 = yes)", says(ctl_problem(ctl, &cc), "minimum") ? 1.0 : 0.0, 1.0,
          0.0);
    cc.out_min = 0.0;
    check("controller: valid settings give no reason (1 = none)", ctl_problem(ctl, &cc) ? 0.0 : 1.0, 1.0, 0.0);
    gen_commands_free(q);
    delete q;
    delete ctl;
    delete f;
}

int main() {'''

old = "int main() {"
if s.count(old) != 1:
    raise SystemExit("anchor main")
s = s.replace(old, FN.replace("\n", nl))
old2 = "    check_feedback();" + nl
if s.count(old2) != 1:
    raise SystemExit("anchor check_feedback call")
s = s.replace(old2, old2 + "    check_named_refusals();" + nl)
if "#include <cstring>" not in s:
    s = s.replace("#include <cmath>", "#include <cmath>" + nl + "#include <cstring>", 1)
open(path, "w", encoding="utf-8", newline="").write(s)
print("patched", path)

# engine/src/gen_mod.cpp (plan Section 126.7): the modulating shapes' edge corrections take the frames since the latest
# event and until the next from the exact 64-bit difference that is the smaller of the two, as blep_sum in
# generator.cpp now does, instead of from the phase as a double; `since` gives way to `since_until`, and edge_sum takes
# the 64-bit phase and the event's phase. The level thresholds keep reading x, now the phase's top 53 bits, which
# compares with 1/4, 1/2 and 3/4 exactly. Run from the repository root.
import pathlib

p = pathlib.Path("engine/src/gen_mod.cpp")
s = p.read_text(encoding="utf-8")
old_funcs = s[s.index("// The corrections of the events of one kind within the stretched edge kernel"):
              s.index("// The shape's value s, or its integral S, at the 64-bit phase P")]
new_funcs = (
    "// Frames since the latest event at the 64-bit phase e and until the next, for the phase P and `period` frames a\n"
    "// cycle, each from the exact difference that is the smaller of the two (as blep_sum in generator.cpp): a double\n"
    "// made of a difference just under 2^64 rounds up to 2^64 and puts an event lying just after the frame on it, while\n"
    "// the level, from the exact comparison, still counts the frame as before it (framework_plan.md, Section 126.6).\n"
    "static void since_until(uint64_t P, uint64_t e, double period, double* since, double* until) {\n"
    "    const uint64_t d = P - e;\n"
    "    if (d < (uint64_t(1) << 63)) {\n"
    "        *since = static_cast<double>(d) / kTwoTo64 * period;\n"
    "        *until = period - *since;\n"
    "    } else {\n"
    "        *until = static_cast<double>(uint64_t(0) - d) / kTwoTo64 * period;\n"
    "        *since = period - *until;\n"
    "    }\n"
    "}\n"
    "\n"
    "// The corrections of the events of one kind within the stretched edge kernel: the events at the 64-bit phase e, one\n"
    "// per `period` frames, about the phase P; the kernel's time axis scaled by alpha (its cutoff 0.45 alpha fs). A step J\n"
    "// gives J times the sum of r(alpha tau); a change D of slope per frame gives D times the sum of q(alpha tau) / alpha\n"
    "// (generator.cpp).\n"
    "static double edge_sum(uint64_t P, uint64_t e, double period, double alpha, bool ramp) {\n"
    "    const double zt = static_cast<double>(kGenEdgeHalfWidth) / alpha;\n"
    "    double since, until;\n"
    "    since_until(P, e, period, &since, &until);\n"
    "    double sum = 0.0;\n"
    "    for (double tau = since; tau < zt; tau += period)\n"
    "        sum += ramp ? gen_blep_ramp_residual(alpha * tau) / alpha : gen_blep_residual(alpha * tau);\n"
    "    for (double tau = -until; tau > -zt; tau -= period)\n"
    "        sum += ramp ? gen_blep_ramp_residual(alpha * tau) / alpha : gen_blep_residual(alpha * tau);\n"
    "    return sum;\n"
    "}\n"
    "\n"
    "// The events' phases: a quarter, a half and three quarters of a cycle.\n"
    "constexpr uint64_t kQuarter = uint64_t(1) << 62, kHalf = uint64_t(1) << 63, kThreeQuarters = kHalf + kQuarter;\n"
    "\n")
assert s.count(old_funcs) == 1
s = s.replace(old_funcs, new_funcs)
calls = [
    ("edge_sum(since(x, 0.25, p), p, alpha, true)", "edge_sum(P, kQuarter, p, alpha, true)"),
    ("edge_sum(since(x, 0.75, p), p, alpha, true)", "edge_sum(P, kThreeQuarters, p, alpha, true)"),
    ("edge_sum(since(x, 0.0, p), p, alpha, true)", "edge_sum(P, 0, p, alpha, true)"),
    ("edge_sum(since(x, 0.5, p), p, alpha, true)", "edge_sum(P, kHalf, p, alpha, true)"),
    ("edge_sum(since(x, 0.0, p), p, alpha, false)", "edge_sum(P, 0, p, alpha, false)"),
    ("edge_sum(since(x, 0.5, p), p, alpha, false)", "edge_sum(P, kHalf, p, alpha, false)"),
]
for old, new in calls:
    n = s.count(old)
    if n < 1:
        raise SystemExit(f"no call {old}")
    s = s.replace(old, new)
assert "since(x" not in s
p.write_text(s, encoding="utf-8", newline="")
print("gen_mod.cpp written")

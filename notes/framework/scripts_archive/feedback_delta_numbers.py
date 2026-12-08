"""Numbers of the plan for feedback from the lock-in and for the output-to-input offset on the lock-in page
(framework_plan.md, Section 24): the loop delay of Eq. (41) from the measured rows of Table 27, the crossover a loop
with that delay allows (Eq. 42), the filter's delay and its attenuation of the 2f term in an example, the part of the
offset that the time stamps do not see (Eq. 43), the phase errors of an offset error (Eqs. 44 and 45), and the phase
walk between two clocks (Eq. 46), and the phase of an AC-coupling high-pass that a constant offset cannot
remove (cases).

Every result is printed with its inputs; the output goes to ../research_records/feedback_delta_numbers_output.txt.
Run:  python feedback_delta_numbers.py
"""
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "research_records" / "feedback_delta_numbers_output.txt"
FS = 48_000.0
LINES = []


def say(text=""):
    print(text)
    LINES.append(text)


# ---- Eq. (41): the loop delay ---------------------------------------------------------------------------------------
# Measured in the output tests (Table 27): the queue measured to the frame playing, T_q, and the latency outside the
# time stamps, T_x, at 48 kHz on the laptop's built-in loudspeakers and microphone.
ROWS = [
    ("Exclusive, event-driven, buffer 10 ms", 103.5, 26.0),
    ("Shared, timer-driven, queue 100 ms", 104.0, 57.8),
    ("Exclusive, timer-driven, device period 2 ms, queue 20 ms", 59.1, 87.5),
]
T_POLL_CAPTURE = 2.0  # ms: the capture thread's poll interval (engine option --poll-ms, default 2)
T_POLL_PROCESS = 2.0  # ms: the processing loop's sleep between passes with live processing (engine_main.cpp)
# The filter of the example: a reference at 1 kHz, two poles of tau = 0.5 ms
F_R, POLES, TAU = 1000.0, 2, 0.5e-3
T_F = POLES * TAU * 1e3  # ms: group delay at low frequency of n equal first-order sections, n tau
att = POLES * 10 * math.log10(1 + (2 * math.pi * 2 * F_R * TAU) ** 2)
say("Filter of the example: f_r = 1000 Hz, 2 poles, tau = 0.5 ms")
say(f"  group delay n tau = {T_F:.2f} ms; attenuation at 2 f_r = 2000 Hz: {att:.1f} dB")
say()


def crossover(t_ms, margin_deg=45.0):
    """Eq. (42): crossover of an integrating loop with a pure delay, for a phase margin."""
    return (90.0 - margin_deg) / (360.0 * t_ms * 1e-3)


say("Eq. (41) T_loop = T_q + T_x + T_c + T_p + T_f, and Eq. (42) f_c = (90 deg - 45 deg) / (360 deg T_loop)")
say(f"  T_c = {T_POLL_CAPTURE} ms (capture poll, at most), T_f = {T_F:.1f} ms; bank in the processing thread: "
    f"T_p = {T_POLL_PROCESS} ms (at most); bank in the capture thread: T_p = 0")
for name, tq, tx in ROWS:
    t_proc = tq + tx + T_POLL_CAPTURE + T_POLL_PROCESS + T_F
    t_capt = tq + tx + T_POLL_CAPTURE + T_F
    say(f"  {name}: T_q + T_x = {tq} + {tx} = {tq + tx:.1f} ms")
    say(f"    processing thread: T_loop = {t_proc:.1f} ms, f_c = {crossover(t_proc):.3f} Hz")
    say(f"    capture thread:    T_loop = {t_capt:.1f} ms, f_c = {crossover(t_capt):.3f} Hz; "
        f"saving {T_POLL_PROCESS:.1f} ms = {100 * T_POLL_PROCESS / t_proc:.1f} % of the loop")
say("  Conditions, not measured on this computer: an interface with T_q + T_x of 10 ms or 5 ms")
for tqx in (10.0, 5.0):
    t_proc = tqx + T_POLL_CAPTURE + T_POLL_PROCESS + T_F
    t_capt = tqx + T_POLL_CAPTURE + T_F
    say(f"    T_q + T_x = {tqx} ms: processing thread T_loop = {t_proc:.1f} ms, f_c = {crossover(t_proc):.2f} Hz; "
        f"capture thread T_loop = {t_capt:.1f} ms, f_c = {crossover(t_capt):.2f} Hz; "
        f"saving {100 * T_POLL_PROCESS / t_proc:.1f} %")
say()

# ---- Eq. (43): the part of the offset outside the time stamps ---------------------------------------------------
say("Eq. (43) Delta = f_s (t0_out - t0_in) + f_s tau; the second term, tau from Table 27 (latency outside the time stamps)")
for tau_ms in (26.0, 98.6):
    say(f"  tau = {tau_ms} ms: f_s tau = {tau_ms * 1e-3 * FS:.0f} frames")
say()

# ---- Eqs. (44) and (45): phase errors from an offset error ----------------------------------------------------------
say("Eq. (44) dtheta = 2 pi h f delta / f_s (h = 1)")
for delta, why in ((0.5, "rounding to whole frames"), (0.02, "largest change over 9.2 s in Table 27, 14 of 15 runs")):
    for f in (1000.0, 10_000.0, 20_000.0):
        d = 2 * math.pi * f * delta / FS
        say(f"  delta = {delta} frames ({why}), f = {f:.0f} Hz: {d:.4f} rad = {math.degrees(d):.2f} deg")
target_deg, f_t = 0.1, 20_000.0
delta_req = math.radians(target_deg) * FS / (2 * math.pi * f_t)
say(f"  delta for {target_deg} deg at {f_t:.0f} Hz: {delta_req:.2e} frames")
say()
coarse_ms = 26.0  # smallest latency outside the time stamps in Table 27: the error of a Delta from time stamps alone
coarse_frames = coarse_ms * 1e-3 * FS
say("Eq. (45) after auto-phase at f_1, the error at f_2: dtheta = 2 pi h (f_2 - f_1) delta / f_s")
say(f"  delta = {coarse_frames:.0f} frames (a Delta from time stamps alone, {coarse_ms} ms short)")
for df in (1.0, 10.0):
    d = 2 * math.pi * df * coarse_frames / FS
    say(f"    f_2 - f_1 = {df:.0f} Hz: {d:.3f} rad = {math.degrees(d):.1f} deg")
say()

# ---- what a constant offset cannot remove: the phase of an AC-coupling high-pass (cases, not measured) -----------
say("Phase lead of a first-order high-pass, arctan(f_hp / f); corners are cases, not measured on this laptop")
for f_hp in (2.0, 20.0):
    parts = [f"{f:.0f} Hz: {math.degrees(math.atan(f_hp / f)):.2f} deg" for f in (20.0, 100.0, 1000.0)]
    say(f"  f_hp = {f_hp:.0f} Hz: " + ", ".join(parts))
say()

# ---- Eq. (46): two clocks ---------------------------------------------------------------------------------------------
say("Eq. (46) d theta / dt = 2 pi h f epsilon (h = 1, f = 1000 Hz)")
for eps, why in ((0.05e-6, "one clock, the largest change in Table 27 (0.05 ppm)"), (10e-6, "case: 10 ppm"),
                 (100e-6, "case: 100 ppm")):
    rate = 2 * math.pi * 1000.0 * eps
    say(f"  epsilon = {eps:.2e} ({why}): {rate:.3e} rad/s = {math.degrees(rate):.3g} deg/s; "
        f"offset drift epsilon f_s = {eps * FS:.3g} frames/s")

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text("\n".join(LINES) + "\n", encoding="utf-8")
print(f"written {OUT.name}")

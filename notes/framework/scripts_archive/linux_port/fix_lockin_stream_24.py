"""The lock-in stream's 24 channels in the check and the interface (framework_plan.md, Sections 37.5 and 92.5): since
0841e172 a frame holds X and Y of the 8 demodulators and then four values of each of the 2 PLLs (interfaces.md,
Section 16.2), which frontend/checks/lockin_end_to_end_check.py still counted as 16, failing on the Linux test
computer. The check now asks 24, finds the demodulators 2 to 8 and both PLLs NaN while off, and, with PLL 1 locked on
the tone, its frequency f_hi + f_lo, its lock and its phase error in the stream's last frame, PLL 2 NaN.
interfaces.md's lock-in message (kind 4) says 24 channels with the PLLs' columns. e2e_suite_linux.sh takes checks to
run after the Python program. Run from the repository's root."""
import pathlib


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{path}: found {s.count(old)} times:\n{old}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


edit("frontend/checks/lockin_end_to_end_check.py", [
    ("""        if fr:
            check("stream: channels", fr[0][2].shape[0], 16, 0)
""",
     """        if fr:
            # X and Y of the 8 demodulators, then four values of each of the 2 PLLs (interfaces.md, Section 16.2)
            check("stream: channels (X and Y of 8 demodulators, then 4 of each of 2 PLLs)", fr[0][2].shape[0], 24, 0)
"""),
    ("""            check("stream: demodulators 2 to 8 off, NaN in their columns (values that are not NaN)",
                  float(np.count_nonzero(np.isfinite(last[2:]))), 0.0, 0)
""",
     """            check("stream: demodulators 2 to 8 off, NaN in their columns (values that are not NaN)",
                  float(np.count_nonzero(np.isfinite(last[2:16]))), 0.0, 0)
            check("stream: both PLLs off, NaN in their 8 columns (values that are not NaN)",
                  float(np.count_nonzero(np.isfinite(last[16:24]))), 0.0, 0)
"""),
    ("""            check("PLL frequency (Hz)", q["freq_hz"], args.freq, 0.5)
""",
     """            check("PLL frequency (Hz)", q["freq_hz"], args.freq, 0.5)
            # PLL 1 in the stream's frames (interfaces.md, Section 16.2): its frequency as f_hi + f_lo in channels 16
            # and 17, its lock in 18, its phase error (rad rms) in 19; PLL 2, off, NaN in 20 to 23
            page.frames.clear()
            await asyncio.sleep(1.0)
            fr = list(page.frames)
            check_at_least("stream with PLL 1 locked: frames in 1 s", sum(f[2].shape[1] for f in fr), 1)
            if fr:
                last = np.concatenate([f[2] for f in fr], axis=1).astype(np.float64)[:, -1]
                check("stream, PLL 1: f_hi + f_lo in the last frame (Hz)", last[16] + last[17], args.freq, 0.5)
                check("stream, PLL 1: f_hi + f_lo against the snapshot's frequency (Hz)", last[16] + last[17],
                      page.snap["plls"][0]["freq_hz"], 0.5)
                check("stream, PLL 1: lock in the last frame (1 = locked)", last[18], 1.0, 0)
                check("stream, PLL 1: phase error under the lock limit of 0.5 rad rms (1 = yes)",
                      float(np.isfinite(last[19]) and last[19] < 0.5), 1.0, 0)
                check("stream, PLL 2 off: NaN in its 4 columns (values that are not NaN)",
                      float(np.count_nonzero(np.isfinite(last[20:24]))), 0.0, 0)
"""),
])

edit("notes/framework/interfaces.md", [
    ("""A lock-in message (kind 4) carries the lock-in stream's new frames as the gateway's reader got them: `channels` is
16 ($X$ and $Y$ of demodulators 1 to 8, in that order, Section 16.2), `points` the frames, `x0` the first frame's time
(s), its capture index over the capture rate (Section 16.2, the time of a frame), `dx` the frame interval, 1 over the
output rate; it is followed by 16 × `points` 32-bit floats, channel after channel, in FS rms, NaN where a demodulator
has no value.""",
     """A lock-in message (kind 4) carries the lock-in stream's new frames as the gateway's reader got them: `channels` is
24 (the frame of Section 16.2: $X$ and $Y$ of demodulators 1 to 8, in that order, then four values of each of the two
PLLs), `points` the frames, `x0` the first frame's time (s), its capture index over the capture rate (Section 16.2,
the time of a frame), `dx` the frame interval, 1 over the output rate; it is followed by 24 × `points` 32-bit floats,
channel after channel: the demodulators' in FS rms, NaN where a demodulator has no value, and the PLLs' as Section
16.2 gives them (the frequency in two parts in Hz, the lock 1 or 0, the phase error in rad rms; NaN for a PLL that is
off)."""),
])

edit("notes/framework/scripts_archive/linux_port/e2e_suite_linux.sh", [
    ("""# Run on that computer: bash e2e_suite_linux.sh <log folder> <run_checks_linux.sh> [python, default ~/anaconda3/bin/python3]
""",
     """# Run on that computer: bash e2e_suite_linux.sh <log folder> <run_checks_linux.sh> [python, default ~/anaconda3/bin/python3]
#   [check.py ...]   (checks named: only those, as run_checks_linux.sh takes them)
"""),
    ("""bash "$RUNNER" ~/scm-linux "$L/suite" "$PY" > "$L/summary.txt" 2>&1
""",
     """bash "$RUNNER" ~/scm-linux "$L/suite" "$PY" "${@:4}" > "$L/summary.txt" 2>&1
"""),
])

"""The pilot's rms is its peak over sqrt 3 (uniform noise of peak A), not A / 3: correct the check's reference and the
weak path's gain in dsp_checks.cpp and in the archived block. Run from the repository's root."""
import pathlib

files = [pathlib.Path("engine/diagnostics/dsp_checks.cpp"),
         pathlib.Path("notes/framework/scripts_archive/fra_align_delay/dsp_check_fra_alignment.cpp.txt")]
pairs = [
    ('    check("run 1: its pilot played (rms over the pilot\'s middle; 0.1 / 3, uniform noise / sqrt 3)",\n'
     '          loop.rms(first + 240, first + pilot - 240), 0.1 / 3.0, 0.002);',
     '    check("run 1: its pilot played (rms over the pilot\'s middle; uniform noise of peak 0.1: 0.1 / sqrt 3)",\n'
     '          loop.rms(first + 240, first + pilot - 240), 0.1 / std::sqrt(3.0), 0.002);'),
    ('    // A weak path: the pilot\'s rms 0.1 / 3 times g against noise of 0.05 rms, a per-sample signal-to-noise ratio\n'
     '    // b = (0.0333 g / 0.05)^2 = 1e-3 (-30 dB) for g = 0.04743, and quality sqrt(b / (1 + b)) = 0.0316 with a scatter of\n'
     '    // 1 / sqrt(N): 3 s (N = 144000) find it above 6 / sqrt(N) = 0.0158.\n'
     '    loop.gain = 0.05 * std::sqrt(1e-3) / (0.1 / 3.0);',
     '    // A weak path: the pilot\'s rms 0.1 / sqrt 3 times g against noise of 0.05 rms, a per-sample signal-to-noise ratio\n'
     '    // b = (0.0577 g / 0.05)^2 = 1e-3 (-30 dB) for g = 0.02739, and quality sqrt(b / (1 + b)) = 0.0316 with a scatter\n'
     '    // of 1 / sqrt(N): 3 s (N = 144000) find it above 6 / sqrt(N) = 0.0158.\n'
     '    loop.gain = 0.05 * std::sqrt(1e-3) / (0.1 / std::sqrt(3.0));'),
]
for p in files:
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{p}: expected one {old[:60]!r}, found {s.count(old)}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(p, "fixed")

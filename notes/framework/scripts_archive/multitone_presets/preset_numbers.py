"""Numbers of plan Section 123: for each two- and three-tone preset, the tones' frequencies as the multitone source
plays them (each on the nearest bin of its period, k = round(f N / fs), engine/src/generator.cpp gen_add_multitone),
at 48 kHz and 44.1 kHz with the default period of 65536 frames; each tone's amplitude for a combined peak of 1 FS
(amplitudes in the preset's ratio, summing to 1, as the Sweeps page's sweep_twin_tones does), the combined rms and the
crest factor of the sum, and the RMS level REW's definition would give for the same tones (the rms of the sum, in dB
re a full-scale sine). No arguments; prints the table. The ten signals the build offers (DIN at 70 Hz and
CCIF at 13 kHz added at the user's choice).
"""
import math

PRESETS = [  # name, tones (Hz), amplitude ratios (largest first as written)
    ("SMPTE", [60.0, 7000.0], [4.0, 1.0]),
    ("DIN", [250.0, 8000.0], [4.0, 1.0]),
    ("DIN, 70 Hz", [70.0, 7000.0], [4.0, 1.0]),        # the user's addition, built
    ("CCIF", [19000.0, 20000.0], [1.0, 1.0]),
    ("CCIF, 13 kHz", [13000.0, 14000.0], [1.0, 1.0]),  # the user's addition, built
    ("AES17 MD", [41.0, 7993.0], [4.0, 1.0]),
    ("AES17 DFD", [18000.0, 20000.0], [1.0, 1.0]),
    ("Borberly", [9000.0, 19030.0, 20000.0], [1.0, 1.0, 1.0]),
    ("Cordell", [9000.0, 10050.0, 20000.0], [1.0, 1.0, 1.0]),
    ("Klingelnberg", [10504.0, 19027.0, 19997.0], [1.0, 1.0, 1.0]),
]
N = 65536

for name, f, r in PRESETS:
    a = [x / sum(r) for x in r]                       # amplitudes for a combined peak of 1 FS
    rms = math.sqrt(sum(x * x for x in a) / 2.0)       # rms of a sum of sines at distinct frequencies
    crest_db = 20 * math.log10(1.0 / rms)              # peak 1 over the rms
    rms_dbfs = 20 * math.log10(rms * math.sqrt(2.0))   # dB re a full-scale sine's rms (1/sqrt 2)
    played = []
    for fs in (48000.0, 44100.0):
        played.append(" ".join(f"{round(x * N / fs) * fs / N:.2f}" for x in f))
    levels = " ".join(f"{20 * math.log10(x):.2f}" for x in a)
    print(f"{name:13s} tones {f}  each tone dB re the peak: {levels}  rms {rms_dbfs:.2f} dBFS(sine)  "
          f"crest {crest_db:.2f} dB\n{'':13s} played at 48 kHz: {played[0]}   at 44.1 kHz: {played[1]}")

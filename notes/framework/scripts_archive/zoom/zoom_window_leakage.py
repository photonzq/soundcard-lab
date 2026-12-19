"""Numbers for plan Section 99.10, question 3 (the window over a zoom record): how far below a component lying half way
between two lines its leakage reaches 10 and 100 lines away, for Hann, HFT144D and Albrecht's 7-term window, with the
coefficients as engine/src/spectrum.cpp stores them (plan Table 123), as cosine sums w_j = sum_k (-1)^k a_k
cos(2 pi k j / N) over a record of N = 4096 points (periodic, as window_fill_d makes them). The leakage at d lines is
|sum_j w_j exp(-i 2 pi d j / N)| / sum_j w_j for d = 10.5 and 100.5, in dB; and each window's noise bandwidth in lines,
N sum w^2 / (sum w)^2 (Table 123's NENBW).

Run:  python zoom_window_leakage.py      (under a second)
"""
import numpy as np

N = 4096
WINDOWS = {  # plan Table 123 (engine/src/spectrum.cpp, window_fill_d)
    "hann": [0.5, 0.5],
    "hft144d": [1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360],
    "albrecht7": [2.712203605850388e-001, 4.334446123274422e-001, 2.180041228929303e-001, 6.578534329560609e-002,
                  1.076186730534183e-002, 7.700127105808265e-004, 1.368088305992921e-005],
}

if __name__ == "__main__":
    j = np.arange(N)
    for name, a in WINDOWS.items():
        w = sum(((-1) ** k) * c * np.cos(2 * np.pi * k * j / N) for k, c in enumerate(a))
        gain = np.sum(w)
        enbw = N * np.sum(w ** 2) / gain ** 2
        leak = [20 * np.log10(abs(np.sum(w * np.exp(-2j * np.pi * d * j / N))) / gain) for d in (10.5, 100.5)]
        print(f"{name:10s} noise bandwidth {enbw:.4f} lines; leakage of a component between lines, 10.5 lines away "
              f"{leak[0]:.1f} dB, 100.5 lines away {leak[1]:.1f} dB")

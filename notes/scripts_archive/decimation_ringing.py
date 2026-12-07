"""How long a trapezoid's flat top must be when a step passes an audio ADC's linear-phase decimation filter.

Model: a unit step at a random time (sampling phase uniform over one sample) passes an analog low-pass prefilter of
n equal real poles with time constant tau_p (or none), then a linear-phase FIR low-pass designed with the
Parks-McClellan (remez) method to a given passband edge, stopband edge and stopband attenuation, standing in for the
converter's decimation filter. The output is sampled at fs and shaped by a trapezoid (rise k samples, flat top m
samples, flat top normalised to the step), and the flat-top centre sample is compared with 1. The worst error over
the phases is reported against the flat-top length.

The real filter's coefficients are not published; any filter that meets the same passband and stopband edges with the
same attenuation rings for a similar time, which is what this model measures. Inputs are set in SPECS below and in
the call of main(); the printed table is used in the note's Section 12.

Run:  python decimation_ringing.py
"""

import numpy as np
from scipy import signal

FS = 192_000.0
OVERSAMPLE = 64  # fine time grid per output sample for the analog part

SPECS = {
    # name: (fs, passband edge / fs, stopband edge / fs, stopband attenuation dB), from the chips' datasheets:
    # CS5381 DS563F3 p.7 (double and quad speed); AK4621 MS1258-E-02 pp.10-11 (sharp and short-delay at 192 kHz)
    "CS5381 at 96 kHz (0.45/0.68 fs, 92 dB)": (96_000.0, 0.45, 0.68, 92.0),
    "CS5381 at 192 kHz (0.24/0.78 fs, 97 dB)": (192_000.0, 0.24, 0.78, 97.0),
    "AK4621 sharp at 192 kHz (87.0/106 kHz, 100 dB)": (192_000.0, 87.0 / 192.0, 106.0 / 192.0, 100.0),
    "AK4621 short delay at 192 kHz (76.1/141.1 kHz, 79 dB)": (192_000.0, 76.1 / 192.0, 141.1 / 192.0, 79.0),
}


R = 4  # the FIR runs at R*fs and its output is decimated by R, as in the converter's last decimation stage


def design_fir(pass_edge, stop_edge, atten_db):
    """Linear-phase Kaiser-window FIR at R*fs whose edges, as fractions of fs, are pass_edge and stop_edge."""
    width = (stop_edge - pass_edge) / R  # transition width as a fraction of R*fs
    numtaps, beta = signal.kaiserord(atten_db, width * 2.0)
    numtaps = numtaps + (R - numtaps % R) % R + 1  # odd, so that the group delay is an integer at R*fs
    taps = signal.firwin(numtaps, (pass_edge + stop_edge) / 2.0 / R, window=("kaiser", beta), fs=1.0)
    return taps / taps.sum()


def analog_step(t, tau_p, n_poles):
    """Step response of n equal real poles (unit DC gain); t in seconds, 0 before the step."""
    if tau_p <= 0 or n_poles == 0:
        return (t >= 0).astype(float)
    x = np.clip(t / tau_p, 0, None)
    s = np.zeros_like(x)
    term = np.ones_like(x)
    for k in range(n_poles):
        if k > 0:
            term = term * x / k
        s += term
    return np.where(t >= 0, 1.0 - np.exp(-x) * s, 0.0)


def worst_flat_top_error(taps, tau_p, n_poles, k, m, phases=32):
    """Worst |flat-top centre - 1| over sampling phases, for a step through prefilter, FIR and trapezoid."""
    delay_fine = (len(taps) - 1) // 2  # group delay at R*fs
    n_out = len(taps) // R + 4 * k + 2 * m + 64
    worst = 0.0
    for ph in np.arange(phases) / phases:
        n_fine = n_out * R
        # the step sits at t = 0, a fraction ph of an output sample after output sample n_out//4 (before the
        # FIR's delay); the FIR runs at R*fs on the analog signal, and every R-th output is kept
        t = (np.arange(n_fine) / R - n_out // 4 - ph) / FS
        x = analog_step(t, tau_p, n_poles)
        y_fine = np.convolve(x, taps)[:n_fine]
        y = y_fine[delay_fine % R::R][:n_out]
        # trapezoid: difference of two k-sample means separated by k + m samples
        c = np.concatenate([[0.0], np.cumsum(y)])
        avg = (c[k:] - c[:-k]) / k
        tr = avg[k + m:] - avg[:-(k + m)]
        # tr[j] = mean(y[j+k+m .. j+2k+m-1]) - mean(y[j .. j+k-1]); the step reaches y after the FIR's group
        # delay at index i0, so the flat top runs from j = i0-k-m to j = i0-k and its centre is j = i0-k-m//2
        i0 = n_out // 4 + 1 + delay_fine // R
        worst = max(worst, abs(tr[i0 - k - m // 2] - 1.0))
    return worst


def main():
    global FS
    for name, (fs, pe, se, att) in SPECS.items():
        FS = fs
        k = int(round(20e-6 * FS))  # rise of about 20 us
        taps = design_fir(pe, se, att)
        print(f"\nFIR {name}: {len(taps)} taps at {R} x fs, group delay {(len(taps) - 1) / 2 / R:.1f} output "
              f"samples ({(len(taps) - 1) / 2 / R / FS * 1e6:.0f} us); rise k = {k} samples ({k / FS * 1e6:.1f} us)")
        for tau_p, npol, label in ((0.0, 0, "no prefilter"), (2e-6, 2, "2 poles of 2 us")):
            row = []
            for m_us in (10, 20, 40, 80, 160):
                m = max(1, int(round(m_us * 1e-6 * FS)))
                e = worst_flat_top_error(taps, tau_p, npol, k, m)
                row.append(f"{m / FS * 1e6:5.1f} us: {e:8.1e}")
            print(f"  {label:>16s}  " + "  ".join(row))


if __name__ == "__main__":
    main()

"""Budget of a software MCA on a 192 kHz USB audio interface: noise, pile-up, gain drift, decimation-filter ringing.

Equations (numbers as in the survey note, Section 12):
  Eq. 8   white density from a dynamic-range figure:  s_w = (V_pk / sqrt 2) * 10^(-DR/20) / sqrt(B)
  Eq. 9   trapezoid behind a pole-zero correction:     sigma_h^2 = (s_w^2 / tau_r) * [1 + tau_r (tau_r/3 + tau_f/2) / tau_d^2]
  Eq. 10  line width in energy:                        FWHM_E = 2.355 sigma_h / V_pk * E_max / h_max
  Eq. 11  pile-up: clean fraction exp(-n T_s), T_s = 2 tau_r + tau_f; accepted rate peaks at 1/(e T_s)
  Eq. 12  drift that widens a line by at most 1 %:    d_max = 0.208 * FWHM / E

The numerical part integrates a one-sided noise density S(f) through the trapezoid's |H(f)|^2 and the pole-zero
correction's |P(f)|^2 = 1 + 1/(2 pi f tau_d)^2, so that a measured noise spectrum can replace the white density.
Each check prints value, reference, error and tolerance (no assert suite).

Run:  python soundcard_mca_budget.py            (checks, then the tables used in the note)
"""

import math

import numpy as np

FWHM_PER_SIGMA = 2.0 * math.sqrt(2.0 * math.log(2.0))


def check(name, value, reference, tol):
    err = abs(value - reference)
    print(f"{'ok  ' if err <= tol else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, "
          f"error {err:.3g}, tolerance {tol:.3g}")


# --- noise -----------------------------------------------------------------------------------------------------
def white_density(dr_db, v_pk=1.0, bw=20e3):
    """One-sided white density (units of v_pk per sqrt(Hz)) for a dynamic range dr_db (re a full-scale sine of
    peak v_pk) measured unweighted over bw."""
    return (v_pk / math.sqrt(2.0)) * 10 ** (-dr_db / 20.0) / math.sqrt(bw)


def sigma_h_white(s_w, tau_r, tau_f, tau_d=math.inf):
    """Eq. 9: rms height noise of a trapezoid (flat top normalised to the step) behind a pole-zero correction."""
    pz = 0.0 if math.isinf(tau_d) else tau_r * (tau_r / 3.0 + tau_f / 2.0) / tau_d ** 2
    return math.sqrt(s_w ** 2 / tau_r * (1.0 + pz))


def trapezoid_h2(f, tau_r, tau_f):
    """|H(f)|^2 of the trapezoid's impulse response (+1/tau_r for tau_r, gap tau_f, -1/tau_r for tau_r)."""
    x = np.pi * f * tau_r
    sinc2 = np.where(x == 0, 1.0, (np.sin(x) / np.where(x == 0, 1.0, x)) ** 2)
    return sinc2 * 4.0 * np.sin(np.pi * f * (tau_r + tau_f)) ** 2


def sigma_h_spectrum(f, s_one_sided, tau_r, tau_f, tau_d=math.inf, f_restorer=0.0):
    """sigma_h^2 = integral S(f) |H|^2 |P|^2 df over the given grid (one-sided S). f_restorer cuts |P|^2's low end
    the way a baseline restorer does (|P|^2 limited to its value at f_restorer)."""
    h2 = trapezoid_h2(f, tau_r, tau_f)
    if math.isinf(tau_d):
        p2 = np.ones_like(f)
    else:
        ff = np.maximum(f, f_restorer) if f_restorer > 0 else f
        p2 = 1.0 + 1.0 / (2 * np.pi * ff * tau_d) ** 2
    return math.sqrt(np.trapezoid(s_one_sided * h2 * p2, f))


def fwhm_energy(sigma_h_over_vpk, e_max, h_max):
    """Eq. 10."""
    return FWHM_PER_SIGMA * sigma_h_over_vpk * e_max / h_max


# --- pile-up -----------------------------------------------------------------------------------------------------
def span(tau_r, tau_f):
    return 2.0 * tau_r + tau_f


def clean_fraction(n, tau_r, tau_f):
    return math.exp(-n * span(tau_r, tau_f))


def max_accepted(tau_r, tau_f):
    return 1.0 / (math.e * span(tau_r, tau_f))


# --- drift -------------------------------------------------------------------------------------------------------
def drift_limit(fwhm_rel, widening=0.01):
    """Largest total gain change d (uniform over the run) that widens a Gaussian line by at most `widening`:
    sigma'^2 = sigma^2 + (d E)^2 / 12  ->  d = sigma/E * sqrt(12((1+w)^2 - 1))."""
    sigma_rel = fwhm_rel / FWHM_PER_SIGMA
    return sigma_rel * math.sqrt(12.0 * ((1.0 + widening) ** 2 - 1.0))


def measured_fwhm_of_convolution(sigma, width, n=400001):
    """FWHM of a Gaussian (sigma) convolved with a uniform of full width `width`, found numerically."""
    x = np.linspace(-10 * sigma - width, 10 * sigma + width, n)
    g = np.exp(-x ** 2 / (2 * sigma ** 2))
    u = (np.abs(x) <= width / 2).astype(float)
    c = np.convolve(g, u, mode="same") if width > 0 else g
    c /= c.max()
    above = x[c >= 0.5]
    return above.max() - above.min()


def run_checks():
    print("Checks")
    # Eq. 9 against the numerical integral for white noise, without and with the pole-zero term
    f = np.linspace(0.0, 2.0e6, 2_000_001)[1:]
    s_w = 1e-8
    for tau_r, tau_f, tau_d in ((20e-6, 10e-6, math.inf), (20e-6, 10e-6, 50e-6), (50e-6, 20e-6, 100e-6)):
        num = sigma_h_spectrum(f, np.full_like(f, s_w ** 2), tau_r, tau_f, tau_d)
        ref = sigma_h_white(s_w, tau_r, tau_f, tau_d)
        check(f"Eq. 9 vs integral, tau_r={tau_r*1e6:.0f} us tau_f={tau_f*1e6:.0f} us tau_d={tau_d*1e6:.0f} us",
              num, ref, 0.01 * ref)
    # Eq. 12 against a numerical convolution
    sigma = 1.0
    for fwhm_rel in (0.0135, 0.021, 0.07):
        d = drift_limit(fwhm_rel)
        e = 1.0 / (fwhm_rel / FWHM_PER_SIGMA)  # energy in units of sigma
        fw = measured_fwhm_of_convolution(sigma, d * e)
        check(f"Eq. 12: widening at d_max for FWHM/E={fwhm_rel}", fw / (FWHM_PER_SIGMA * sigma), 1.01, 2e-3)
    check("Eq. 11: 1/(e T_s) for tau_r=20 us, tau_f=20 us", max_accepted(20e-6, 20e-6), 1 / (math.e * 60e-6), 1e-9)


# --- the two interfaces, from measurements (research_records/interfaces_hw_findings.md) ----------------------------
# AV Watch RMAA loopback at 192 kHz (DAC included, so the ADC alone is at most this noisy):
#   Scarlett 2i2 4th gen (CS5381): noise RMS -110.4 dB unweighted; per-bin floor flat near -144 dB to about 48-50 kHz,
#     rising to about -110 dB at 90 kHz (+34 dB), read off the plot (img/avw/2i2_192_part1.png).
#   Topping E2x2 OTG (AK4621, identification uncertain): noise -108.0 dB A-weighted at 192 kHz; floor about -140 dB,
#     steep rise above about 50 kHz to about -114 dB at 90 kHz (+26 dB), as read off the review's plot.
INTERFACES = {
    "Scarlett 2i2 4th gen": dict(dr_unweighted=110.4, rise_db=34.0, f_knee=50e3, f_top=90e3),
    "Topping E2x2 OTG": dict(dr_unweighted=108.0 - 3.0, rise_db=26.0, f_knee=50e3, f_top=90e3),
}
FS = 192_000.0


def shaped_density(f, s_w, rise_db, f_knee, f_top):
    """White s_w^2 below f_knee, rising linearly in dB to +rise_db at f_top, held to fs/2."""
    db = np.clip((f - f_knee) / (f_top - f_knee), 0.0, 1.0) * rise_db
    return s_w ** 2 * 10 ** (db / 10.0)


def software_lowpass_h2(f, f_c, order=2):
    """|H|^2 of an optional software low-pass (Butterworth magnitude) applied before the trapezoid."""
    return 1.0 / (1.0 + (f / f_c) ** (2 * order))


def tables():
    f = np.linspace(1.0, FS / 2, 400_000)
    print("\nConverter's share of the line width, as FWHM / V_pk in ppm of the positive full scale")
    print("(trapezoid flat top 40 us; pole-zero for a 100 us prefilter high-pass; restorer corner 100 Hz)")
    for name, p in INTERFACES.items():
        s_w = white_density(p["dr_unweighted"])
        for tau_r in (10e-6, 20e-6, 50e-6):
            tau_f, tau_d = 40e-6, 100e-6
            white = sigma_h_white(s_w, tau_r, tau_f, tau_d)
            shaped = sigma_h_spectrum(f, shaped_density(f, s_w, p["rise_db"], p["f_knee"], p["f_top"]),
                                      tau_r, tau_f, tau_d, f_restorer=100.0)
            lp = math.sqrt(np.trapezoid(shaped_density(f, s_w, p["rise_db"], p["f_knee"], p["f_top"])
                                        * trapezoid_h2(f, tau_r, tau_f) * software_lowpass_h2(f, 40e3)
                                        * (1 + 1 / (2 * np.pi * np.maximum(f, 100.0) * tau_d) ** 2), f))
            print(f"  {name:22s} rise {tau_r*1e6:4.0f} us: white {FWHM_PER_SIGMA*white*1e6:6.2f} ppm, "
                  f"measured shape {FWHM_PER_SIGMA*shaped*1e6:6.2f} ppm, with a 40 kHz software low-pass "
                  f"{FWHM_PER_SIGMA*lp*1e6:6.2f} ppm")
    print("\nIn energy: multiply ppm by E_max/h_max, e.g. 6 MeV (3 MeV at half scale) or 80 keV (40 keV at half)")
    print("\nPile-up (Eq. 11): clean fraction and the largest accepted rate")
    for tau_r, tau_f in ((10e-6, 20e-6), (20e-6, 40e-6), (50e-6, 40e-6)):
        ts = span(tau_r, tau_f)
        fr = ", ".join(f"{n:>5.0f}/s: {clean_fraction(n, tau_r, tau_f):.3f}" for n in (300, 1000, 3000, 10000))
        print(f"  rise {tau_r*1e6:3.0f} us, flat {tau_f*1e6:3.0f} us, span {ts*1e6:4.0f} us: {fr}; "
              f"max accepted {max_accepted(tau_r, tau_f):6.0f}/s at input {1/ts:6.0f}/s")
    print("\nDrift that widens a line by 1 % (Eq. 12), d_max = 0.208 FWHM/E, in ppm")
    for label, fwhm_rel in (("NaI(Tl) 7 % at 662 keV", 0.07), ("LaBr3 2.8 % at 662 keV", 0.028),
                            ("CdTe 1.2 keV at 122 keV", 1.2 / 122), ("SDD 125 eV at 5.9 keV", 0.125 / 5.9),
                            ("Si-PIN 160 eV at 5.9 keV", 0.160 / 5.9), ("HPGe 1.8 keV at 1332 keV", 1.8 / 1332)):
        d = drift_limit(fwhm_rel)
        print(f"  {label:26s}: {d*1e6:7.0f} ppm; at 100 ppm/K that is {d*1e6/100:5.1f} K, at 20 ppm/K {d*1e6/20:6.1f} K")


if __name__ == "__main__":
    run_checks()
    tables()

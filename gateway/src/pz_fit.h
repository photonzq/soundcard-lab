// The curve fit of a measured frequency response with poles and zeros in s = j f, as the 35670A's and the SR785's
// (framework_plan.md, Section 111; the design as decided in Section 111.14):
//
//   H(f) = K prod(j f - z_i) / prod(j f - p_k) e^{-j 2 pi f T}          (Eq. 449, the roots in hertz)
//
// Each fit solves Levy's problem in polynomials orthonormal over the data (Eqs. 450 to 453), reweighted by
// 1 / |D_prev|^2 until the poles stop moving (Eq. 451), and refines it by maximum likelihood (Eq. 454) with lsq_trf.
// Max Order climbs the orders until a fit is good by the test chosen (Eq. 456 or Eq. 457), tries one zero fewer at a
// time while the fit stays good, and cancels the pole-zero pairs whose removal keeps it good; Fixed Order fits the
// orders given, and cancels pairs on request. Where the reweighted fit is not good, the refinement starts a second time
// from the response's largest peak and the better of the two is kept: in Fixed Order, and for the fit that ends a Max
// Order climb without a good fit (way (b) of Section 111.15, the user's choice). The page's Refine refines the roots
// it is given, alone. Weights come from each point's SNR (Eq. 459), or are uniform or relative; the delay is none,
// entered, or fitted from the phase's slope over the top octave (Eq. 460); poles and zeros entered as fixed are divided
// out of the data and kept.
//
// notes/framework/scripts_archive/pz_fit/pzfit_reference.py is the same algorithm in Python, and checks/pzfit_check.cpp
// compares the two on the plan's responses A to E (gateway/checks/data/pzfit_reference.json).
//
// The primary sources of each part (the plan's equation numbers are pointers to the design notes only):
// - Eq. 450, the linearised problem min sum w |N - H D|^2: E. C. Levy, "Complex-curve fitting", IRE Trans. Automatic
//   Control AC-4(1), 37-43 (1959), https://doi.org/10.1109/TAC.1959.6429401, Eqs. (6) and (10), p. 38 (the error
//   multiplied through by the denominator D, and the sum of its squared real and imaginary parts minimised).
// - Eq. 451, the reweighting by 1 / |D_prev|^2: C. K. Sanathanan and J. Koerner, "Transfer function synthesis as a
//   ratio of two complex polynomials", Argonne National Laboratory report ANL-6716 (May 1963), Eq. (6), p. 6 (the
//   error of iteration L divided by Q(j w)_{L-1}); published under the same title in IEEE Trans. Automatic Control
//   8(1), 56-58 (1963), https://doi.org/10.1109/TAC.1963.1105517.
// - Eqs. 452 and 453, N and D in polynomials orthogonal over the data points, D's with the weight |H|^2, over the
//   positive and the mirrored negative frequencies so that the polynomials have real coefficients: M. H. Richardson
//   and D. L. Formenti, "Parameter estimation from frequency response measurements using rational fraction
//   polynomials", 1st International Modal Analysis Conference (IMAC), Orlando, November 1982, Figs. 12 to 14 and
//   Eqs. (16) to (18), pp. 7 and 8 of Vibrant Technology's re-typeset copy of 15 pages
//   (https://www.vibetech.com/resources/technical-papers/). The polynomials are built here by
//   the Arnoldi process on diag(x), as in P. D. Brubeck, Y. Nakatsukasa and L. N. Trefethen, "Vandermonde with
//   Arnoldi", SIAM Review 63(2), 405-415 (2021), https://doi.org/10.1137/19M130100X (arXiv:1911.09988v1, the codes
//   polyfitA and polyvalA on p. 2 and Section 4 on p. 3), and their roots come from the Hessenberg matrix of that
//   process without conversion to powers (pz_fit.cpp, basis_roots, where Eq. 453 is derived).
// - Eq. 454, maximum likelihood for complex Gaussian noise of known sigma on each point: J. Schoukens, R. Pintelon and
//   J. Renneboog, "Maximum likelihood estimation of the parameters of linear systems", Periodica Polytechnica
//   Electrical Engineering 33(4), 165-182 (1989), Eq. (22), p. 172, whose cost sum |N X - D Y|^2 / (sigma_x^2 |N|^2 +
//   sigma_y^2 |D|^2) becomes sum |Y / X - N / D|^2 / sigma^2 with no input noise (sigma_x = 0, X = 1), and the expected
//   cost N - n_p / 2 of its Eq. (30), p. 174, behind chi2/nu of Eqs. 455 and 456
//   (https://pp.bme.hu/ee/article/download/4596/3701/8354).
// - Eq. 457, the error-to-signal against S0 times the noise-to-signal ratio, S0 = 2 chosen empirically: J. L. Adcock
//   (Hewlett-Packard), "Noise corrected pole and zero analyzer", US patent 4,654,809 (31 March 1987), col. 17,
//   Eqs. (57) and (58).
// - Max Order's climb from one pole and one zero, the reduction of the orders after a good fit, and the start from
//   peaks: Agilent 35670A Operator's Guide, part number 35670-90053 (October 2000), Chapter 16 "Curve Fit", "Max
//   Order Operation" and Table 16-1, p. 16-8.
#pragma once

#include <complex>
#include <cstddef>
#include <functional>
#include <limits>
#include <string>
#include <vector>

enum PzTest { PZ_TEST_CHI2 = 0, PZ_TEST_HP = 1 };
enum PzWeights { PZ_WEIGHTS_SNR = 0, PZ_WEIGHTS_UNIFORM = 1, PZ_WEIGHTS_RELATIVE = 2 };
enum PzDelay { PZ_DELAY_NONE = 0, PZ_DELAY_ENTERED = 1, PZ_DELAY_FITTED = 2 };

// The table's size, the 35670A's: "up to 20 poles and 20 zeros" (Agilent 35670A Operator's Guide, part number
// 35670-90053, p. 16-2), the user's decision D3 (a) of framework_plan.md, Sections 111.10 and 111.12.
constexpr int kPzMaxOrder = 20;  // poles and zeros at most (D3), complex pairs counting two

struct PzSettings {
    bool max_order = true;  // Max Order: climb within the bounds; false: Fixed Order, the orders given
    int poles = 20;         // the bound (Max Order) or the order (Fixed Order), 0 to kPzMaxOrder free poles
    int zeros = 20;
    int test = PZ_TEST_CHI2;      // the test of a good fit
    // Eq. 456: chi2/nu at most 1 + k sqrt(2 / nu). For the right model chi2 follows the chi-square distribution of nu
    // degrees of freedom, of mean nu and standard deviation sqrt(2 nu) (NIST/SEMATECH e-Handbook of Statistical
    // Methods, Section 1.3.6.6.6 "Chi-Square Distribution", https://www.itl.nist.gov/div898/handbook/eda/section3/
    // eda3666.htm), so chi2/nu has mean 1 and standard deviation sqrt(2 / nu), and k counts standard deviations. The
    // default k = 3 is the user's choice (framework_plan.md, Section 111.14, D4; Section 111.4 lists what k = 2, 3 and
    // 5 let through).
    double k = 3.0;               // Eq. 456: chi2/nu at most 1 + k sqrt(2 / nu)
    // Eq. 457: V0 at most S0 R. S0 = 2 is the value that US patent 4,654,809 (col. 17, after Eq. (58)) says was
    // "empirically chosen"; with weights 1 / sigma^2 the test reads about chi2/nu <= S0^2 = 4 (plan Section 111.4).
    double s0 = 2.0;              // Eq. 457: V0 at most S0 R
    int weights = PZ_WEIGHTS_SNR;
    // The floor 0.003 (0.026 dB and 0.17 deg of relative noise) is the user's choice among the cases of plan Section
    // 118.5, O1, built in Section 120: it stands for the errors a point's SNR does not count (distortion, drift, a
    // converter's ripple; Section 111.5). 20 log10(1 + 0.003) = 0.026 dB and 0.003 rad = 0.17 deg.
    double floor = 3e-3;          // Eq. 459: the relative noise of a point at least this (plan Section 118.5, O1)
    int delay_mode = PZ_DELAY_FITTED;  // fitted by default (Section 118.5, O2; the user's choice, Section 120)
    double delay = 0.0;           // seconds, when entered
    double f_lo = 0.0;            // the region in hertz; the points outside it are left out of the fit
    double f_hi = std::numeric_limits<double>::infinity();
    bool cancel = false;          // Fixed Order: cancel the pairs whose removal keeps the fit good
    // the free poles held in the left half-plane (Section 118.5, O3): a pole the reweighted fit puts on the right is
    // moved to its mirror image, and the refinement keeps every free pole's real part at or below 0
    // (B. Gustavsen and A. Semlyen's remedy for unstable poles in vector fitting, IEEE Trans. Power Delivery 14(3),
    // 1052-1061 (1999), https://doi.org/10.1109/61.772353, p. 1053; pz_fit.cpp, flipped). On by default, the user's
    // choice (Section 120).
    bool stable = true;
    std::vector<std::complex<double>> fixed_poles, fixed_zeros;  // hertz; a complex root stands for its pair
    // The page's Refine: the refinement alone, from these free roots (hertz; a complex root stands for its pair), at
    // their orders, with no reweighted fit, no climb and no second start; a fitted delay starts at start_delay.
    // max_order, poles, zeros and cancel are not used then, and the points need no noise.
    bool refine_only = false;
    std::vector<std::complex<double>> start_poles, start_zeros;
    double start_delay = 0.0;
};

struct PzStep {
    int poles = 0, zeros = 0;  // the free orders fitted
    double score = 0.0;        // the test's ratio (at most 1 is good); NaN without noise
};

struct PzResult {
    bool ok = false;
    std::string error;  // why there is no fit, when !ok
    std::string why;    // "good": a good fit; "bounds": none within the bounds, the closest kept; "points": the climb
                        // stopped where a fit would have as many parameters as the data have values; "fixed": Fixed
                        // Order; "refined": the refinement alone from the roots given (refine_only)
    double gain = 0.0;  // K
    double delay = 0.0; // T, seconds
    std::vector<std::complex<double>> poles, zeros;  // all of them, fixed included, each pair as both members
    std::vector<bool> pole_fixed, zero_fixed;        // which were entered as fixed
    std::vector<PzStep> steps;  // the fits made, in order: the climb, then the zeros reduced
    int cancelled = 0;          // poles cancelled with as many zeros
    int free_poles = 0, free_zeros = 0;
    bool has_noise = false;     // the points had a noise (SNR, or the floor): the tests could be made
    double chi2_nu = 0.0;       // 2 sum |H - H_fit|^2 / sigma^2 over 2M - n_par (NaN without noise)
    double score = 0.0;         // the chosen test's ratio for the fit kept
    double es_db = 0.0;         // the error-to-signal level, sum |H - H_fit|^2 over sum |H|^2, in dB
    double ns_db = 0.0;         // the noise-to-signal level, sum sigma^2 over sum |H|^2, in dB (NaN without noise)
    int points = 0;             // the points fitted
    double f_lo = 0.0, f_hi = 0.0;  // the lowest and highest of them
};

// The fit. f in hertz, h the measured response at f, snr_db each point's SNR in dB (NaN where a point has none; empty
// when none has). on_step, when given, is called after each fit of the climb and the reduction, and returns whether to
// go on: false ends the fit without a result, its error "cancelled".
PzResult pz_fit(const std::vector<double>& f, const std::vector<std::complex<double>>& h,
                const std::vector<double>& snr_db, const PzSettings& s,
                const std::function<bool(const PzStep&)>& on_step = nullptr);

// The model of Eq. 449 at the frequencies f; the roots as full lists (both members of each pair).
std::vector<std::complex<double>> pz_synth(const std::vector<double>& f, double gain, double delay,
                                           const std::vector<std::complex<double>>& zeros,
                                           const std::vector<std::complex<double>>& poles);

// Pairs as the tables give them: the real roots and the upper member of each pair (imaginary part > 0), from a full
// list; and back.
std::vector<std::complex<double>> pz_compact(const std::vector<std::complex<double>>& full);
std::vector<std::complex<double>> pz_expand(const std::vector<std::complex<double>>& compact);

// The eigenvalues of the real n x n matrix a (row-major), by ports of EISPACK's balanc, elmhes and hqr (in the public
// domain): balancing, reduction to Hessenberg form by stabilised elementary similarities, and the shifted double QR
// iteration. Returns false if a value is not finite or the iteration does not converge in 30 n steps.
// The limit of 30 n iterations is hqr.f's own (itn = 30*n, line 77 of https://netlib.org/eispack/hqr.f, the version
// dated September 1989), kept by the port; the sources of the three routines are in pz_fit.cpp.
bool pz_eigenvalues(std::vector<double> a, size_t n, std::vector<std::complex<double>>* ev);

// The matrix exponential exp(A) of the real n x n matrix a (row-major) into *out, by A. H. Al-Mohy & N. J. Higham's
// scaling and squaring algorithm as SciPy's scipy.linalg.expm implements it (pz_fit.cpp; framework_plan.md, Section
// 167.7). If given, *m receives the degree of the Pade approximant (3, 5, 7, 9 or 13; 0 for a diagonal matrix, whose
// entries are exponentiated directly) and *s the number of squarings. False if n is 0, a has not n * n entries, or the
// Pade denominator is singular (only when a is not finite).
bool pz_expm(const std::vector<double>& a, size_t n, std::vector<double>* out, int* m = nullptr, int* s = nullptr);

// One reweighted orthonormal fit (Eqs. 450 to 453, at most 30 passes of Eq. 451), as pzfit_reference.linear_fit:
// the roots in hertz, grouped and ordered (real roots alone, pairs as upper then lower, by modulus), and the gain
// of least weighted squares for them. w are the weights (1 / sigma^2 for SNR weights).
// The cap of 30 passes and the stop when no pole moves by more than 1e-9 of its modulus are design choices, taken
// from the Python reference (pz_fit_candidates.py, fit_rfp's iters=30 and tol=1e-9; framework_plan.md, Section
// 111.15); Section 111.3 found the reweighting to reach the noise in 5 to 13 passes on its five test responses.
struct PzLinear {
    std::vector<std::complex<double>> zeros, poles;
    double k = 0.0;
    int passes = 0;
};
bool pz_linear_fit(const std::vector<double>& f, const std::vector<std::complex<double>>& h,
                   const std::vector<double>& w, int n_poles, int n_zeros, PzLinear* out, std::string* error);

// Continuous-time impulse and step response of the rational model of Eq. 449 (roots in Hz, delay in s).
// Impulse is h(t) in 1/s (excluding any feedthrough K * delta(t - delay) when zeros.size() == poles.size());
// step is s(t) (dimensionless). Requires a causal, proper (Z <= P) and stable (Re(p) <= 0) model.
// Why these conditions: with more zeros than poles the impulse response holds derivatives of delta(t), which no
// sampled curve shows; a pole on the right gives, as a causal system, a term e^{pt} that grows without bound (on the
// imaginary axis it is an anticausal term instead, framework_plan.md, Section 118.6, Eq. 475). The step metrics are
// the 10 % to 90 % rise time and the overshoot in percent of the final value, as K. J. Astrom and R. M. Murray define
// them (Feedback Systems, 2nd ed., v3.1.5, 2020, Ch. 6, Section 6.3 "Input/Output Response", p. 6-21 and Figure 6.9,
// https://www.cds.caltech.edu/~murray/books/AM08/pdf/fbs-linsys_24Jul2020.pdf).
struct PzTimeResult {
    bool ok = false;
    std::string error;
    std::string note;
    bool has_delta = false;
    double delta_weight = 0.0;
    double delay_s = 0.0;
    std::vector<double> t_s;
    std::vector<double> impulse;
    std::vector<double> step;
    double steady_state = std::numeric_limits<double>::quiet_NaN();
    double step_overshoot_pct = std::numeric_limits<double>::quiet_NaN();
    double step_rise_ms = std::numeric_limits<double>::quiet_NaN();
};
PzTimeResult pz_time_response(double gain, double delay, const std::vector<std::complex<double>>& zeros,
                              const std::vector<std::complex<double>>& poles, double t_start_s, double t_end_s,
                              int n_points);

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

constexpr int kPzMaxOrder = 20;  // poles and zeros at most (D3), complex pairs counting two

struct PzSettings {
    bool max_order = true;  // Max Order: climb within the bounds; false: Fixed Order, the orders given
    int poles = 20;         // the bound (Max Order) or the order (Fixed Order), 0 to kPzMaxOrder free poles
    int zeros = 20;
    int test = PZ_TEST_CHI2;      // the test of a good fit
    double k = 3.0;               // Eq. 456: chi2/nu at most 1 + k sqrt(2 / nu)
    double s0 = 2.0;              // Eq. 457: V0 at most S0 R
    int weights = PZ_WEIGHTS_SNR;
    double floor = 3e-3;          // Eq. 459: the relative noise of a point at least this (plan Section 118.5, O1)
    int delay_mode = PZ_DELAY_FITTED;  // fitted by default (Section 118.5, O2)
    double delay = 0.0;           // seconds, when entered
    double f_lo = 0.0;            // the region in hertz; the points outside it are left out of the fit
    double f_hi = std::numeric_limits<double>::infinity();
    bool cancel = false;          // Fixed Order: cancel the pairs whose removal keeps the fit good
    // the free poles held in the left half-plane (Section 118.5, O3): a pole the reweighted fit puts on the right is
    // moved to its mirror image, and the refinement keeps every free pole's real part at or below 0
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

// Filter coefficients designed by other tools (pyfda, SciPy, MATLAB's Filter Designer, Octave) for the generator
// filter's "coefficients" block (interfaces.md, Section 25) and the input filter's imported part (Section 20); both
// are described in interfaces.md, Section 32, and framework_plan.md, Section 64.
//
// A set holds one of three forms, each at the sample rate it was designed for:
//
//   sos   second-order sections as SciPy and MATLAB write them, rows b0 b1 b2 a0 a1 a2; each row is divided by its a0.
//   zpk   zeros and poles in the z-plane and the gain k (SciPy's output="zpk", MATLAB's [z, p, k]); complex roots come
//         in conjugate pairs, and the roots are paired into sections as scipy.signal.zpk2sos pairs them ("nearest").
//         (scipy/signal/_filter_design.py, zpk2sos, lines 1487-1798, tag v1.18.1, by genfilter_design.cpp's
//         gfd_zpk2sos.)
//   fir   FIR taps of any length and shape: symmetric, antisymmetric, minimum phase or none of these.
//
// The gain multiplies the whole filter: SciPy's k, the product of MATLAB's scale values (SOS with G), or 1. A set is
// used only at the rate it was designed for, since the same coefficients at another rate move every frequency.
#pragma once

#include <array>
#include <complex>
#include <string>
#include <vector>

#include "yyjson.h"

// The limits of what a page's message may carry (interfaces.md, Section 25.1, for the generator filter: 48 sections,
// 4095 taps); 96 roots is 2 x 48, two per section, and 120 is the label's length in bytes of UTF-8 (coeff_import.cpp
// cuts it at a character boundary), a design choice.
constexpr int kCoeffMaxRows = 48;     // sections a set may hold (the generator filter's limit)
constexpr int kCoeffMaxRoots = 96;    // zeros, and poles, a set may hold (48 sections)
constexpr int kCoeffMaxTaps = 4095;   // taps a set may hold (the generator filter's limit)
constexpr int kCoeffMaxLabel = 120;   // characters of the label

struct CoeffSet {
    std::string form;   // "sos", "zpk" or "fir"
    double fs_hz;       // the rate the coefficients were designed at; 0 for none given
    double gain;        // the overall factor
    std::vector<std::array<double, 6>> sos;  // b0 b1 b2 a0 a1 a2 per row
    std::vector<std::complex<double>> zeros, poles;
    std::vector<double> fir;
    std::string label;  // a name the page gives it, for example the file's
};

// The set a new block or part starts with: one tap of 1 at the rate fs_hz.
CoeffSet coeff_default(double fs_hz);
// The set in the fields of a page's object (form, fs_hz, gain, label and the form's own field: sos, zeros and poles,
// or fir); only the form's fields are read. False with the reason, starting with `name`, if a field is not as it
// should be or holds more than the limits above.
bool coeff_from_json(yyjson_val* obj, const std::string& name, CoeffSet* out, std::string* why);
// The set's fields added to an object (the same fields; a zero or pole as [re, im]).
void coeff_into_json(yyjson_mut_doc* d, yyjson_mut_val* obj, const CoeffSet& c);
bool coeff_equal(const CoeffSet& a, const CoeffSet& b);

// What the set makes at the stream's rate fs: sections b0 b1 b2 1 a1 a2 and taps, the gain folded into the first
// section (or into the taps; a zpk set of no roots makes one section b0 = k). False with the reason if the set was
// designed for another rate, holds more than max_sections sections or max_taps taps, has a row with a0 = 0, a root
// without its conjugate, a pole on or outside the unit circle, or a value that is not finite.
// (Plan Section 64.3. "Another rate" means more than 1e-9 of fs away, a design choice; a pole is stable when |p| < 1,
// the condition for a causal recursive filter's impulse response, sum_n c p^n, to decay.)
bool coeff_realize(const CoeffSet& c, double fs, int max_sections, int max_taps,
                   std::vector<std::array<double, 6>>* sos, std::vector<double>* taps, std::string* why);
// +1 if the taps are symmetric (h[n] = h[L-1-n]), -1 if antisymmetric (h[n] = -h[L-1-n]), each within 1e-9 of the
// largest tap's size, 0 otherwise. A symmetric or antisymmetric FIR has the constant delay (L - 1) / 2 samples.
// (Plan Section 64.1, Eqs. 251 and 252: about the centre c = (L - 1)/2 the taps' terms pair up so that the response is
// e^{-i w c} times a real, or -i times a real, amplitude. The tolerance 1e-9 is a design choice whose reason the plan
// records there: coefficients printed with fewer digits still count as symmetric.)
int coeff_fir_symmetry(const std::vector<double>& h);
// A short text of the set: "FIR, 101 taps", "6 second-order sections", "4 zeros and 4 poles (2 sections)", with the
// label in brackets when it has one.
std::string coeff_summary(const CoeffSet& c);

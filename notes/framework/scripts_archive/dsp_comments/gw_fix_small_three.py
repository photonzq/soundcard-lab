"""The three small gateway fixes: the 2.83 V sensitivity with 2.83^2 = 8.0089 (ts_params), the duplicate declaration
in calibration_calc.h, and the 18-byte fmt chunk with cbSize = 0 in the impulse WAV (fra_calc.cpp and fra.py)."""
import sys
from pathlib import Path
root = Path(sys.argv[1])


def edit(rel, reps):
    p = root / rel
    t = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in t
    t = t.replace("\r\n", "\n")
    for a, b in reps:
        assert t.count(a) == 1, (rel, a[:70])
        t = t.replace(a, b)
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(rel, "edited")


edit("gateway/src/ts_params.h", [(
"""constexpr double kTsRefPressure = 20e-6;  // p_ref = 20 uPa
""",
"""constexpr double kTsRefPressure = 20e-6;  // p_ref = 20 uPa
// 2.83 V rms, the drive voltage of the second sensitivity figure: LIMP manual v1.9.8, Table 5.1, p. 32, which gives
// L_p(2.83 V / 1 m) = L_p(1 W / 1 m) + 20 log(2.83 / sqrt(R_E)). (2.83 V is the voltage that puts 1 W into 8 ohm, rounded:
// sqrt(8) = 2.828.)
constexpr double kTsSensitivityVolts = 2.83;
"""),
])
edit("gateway/src/ts_params.cpp", [(
"""        // 2.83 V rms across R_e delivers 2.83^2 / R_e = 8.0089 / R_e W, so the sensitivity at 2.83 V is the 1 W one
        // plus 10 log10(8.0089 / R_e) (LIMP Table 5.1: + 20 log(2.83 / sqrt(R_E))). The code takes 8, i.e. 2.828 V =
        // sqrt(8) V, which reads 10 log10(8.0089 / 8) = 0.0048 dB below LIMP's figure.
        res.spl_283v_db = res.spl_1w_db + 10.0 * std::log10(8.0 / re);""",
"""        // 2.83 V rms across R_e delivers 2.83^2 / R_e = 8.0089 / R_e W, so the sensitivity at 2.83 V is the 1 W one
        // plus 10 log10(8.0089 / R_e), LIMP's + 20 log(2.83 / sqrt(R_E)) (Table 5.1; kTsSensitivityVolts in
        // ts_params.h). The code used to take 8, that is sqrt(8) = 2.828 V, which read 10 log10(8.0089 / 8) =
        // 0.0048 dB below LIMP's figure.
        res.spl_283v_db = res.spl_1w_db + 10.0 * std::log10(kTsSensitivityVolts * kTsSensitivityVolts / re);"""),
])
edit("gateway/checks/ts_params_check.cpp", [(
"""    const double spl283_true = spl1w_true + 10.0 * std::log10(8.0 / drv.re);""",
"""    // + 20 log10(2.83 / sqrt(R_e)), LIMP manual v1.9.8, Table 5.1, p. 32, written out
    const double spl283_true = spl1w_true + 20.0 * std::log10(2.83 / std::sqrt(drv.re));"""),
])
edit("gateway/src/calibration_calc.h", [(
"""    bool ref_is_self = false;
};

// Designs a pair of Schur all-pass cascades (ap_a, ap_b) jointly so arg(H_a) - arg(H_b) matches phi_res_b - phi_res_a
// within phase_tol_deg using as few all-pass sections as possible (ideal for 2-channel Match channels).
bool cal_design_matched_allpass_pair(const std::vector<double>& f, const std::vector<double>& phi_res_a_rad,
                                     const std::vector<double>& phi_res_b_rad, const std::vector<double>& weight,
                                     double fs, double phase_tol_deg, int max_ap_a, int max_ap_b,
                                     std::vector<Biquad>* out_ap_a, std::vector<int>* out_kinds_a,
                                     std::vector<Biquad>* out_ap_b, std::vector<int>* out_kinds_b,
                                     double* out_max_phase_deg, double* out_rms_phase_deg, std::string* err);

""",
"""    bool ref_is_self = false;
};

"""),
])
edit("gateway/src/fra_calc.cpp", [
(
"""    // The sizes: fmt 16 bytes (2 + 2 + 4 + 4 + 2 + 2), dwAvgBytesPerSec = 4 * rate and wBlockAlign = 4 for one channel
    // of 4-byte samples; fact 4 bytes; cue 4 + 24 = 28 bytes for one cue point. The 1991 specification requires the
    // fact chunk for compressed formats; Kabal's page reads the later documents as requiring it for every non-PCM
    // format, which includes floating point. That page also says a non-PCM fmt chunk carries cbSize (18 bytes, cbSize
    // = 0), which this 16-byte chunk, like fra.py's (ImpulseResponse.wav), leaves out. The cue point marks the
    // impulse's time origin: dwSampleOffset = -first_frame, the sample at t = 0 within the data chunk.""",
"""    // The sizes: fmt 18 bytes (2 + 2 + 4 + 4 + 2 + 2, then the 2-byte cbSize), dwAvgBytesPerSec = 4 * rate and
    // wBlockAlign = 4 for one channel of 4-byte samples; fact 4 bytes; cue 4 + 24 = 28 bytes for one cue point. The 1991
    // specification requires the fact chunk for compressed formats; Kabal's page reads the later documents as
    // requiring it for every non-PCM format, which includes floating point. That page also says a non-PCM fmt chunk
    // carries cbSize, the size of an extension that follows it: 18 bytes with cbSize = 0 for floating point, which has
    // no extension. The chunk used to be the 16 bytes of PCM, without cbSize, as fra.py's (ImpulseResponse.wav) was;
    // both now write the 18. The cue point marks the impulse's time origin: dwSampleOffset = -first_frame, the sample
    // at t = 0 within the data chunk."""),
(
"""    // fmt chunk: 16 bytes, IEEE float (format 3), mono, 32-bit.
    chunks.append("fmt ", 4);
    append_u32_le(&chunks, 16);
    append_u16_le(&chunks, 3);
    append_u16_le(&chunks, 1);
    append_u32_le(&chunks, rate);
    append_u32_le(&chunks, 4u * rate);
    append_u16_le(&chunks, 4);
    append_u16_le(&chunks, 32);""",
"""    // fmt chunk: 18 bytes, IEEE float (format 3), mono, 32-bit, cbSize 0.
    chunks.append("fmt ", 4);
    append_u32_le(&chunks, 18);
    append_u16_le(&chunks, 3);
    append_u16_le(&chunks, 1);
    append_u32_le(&chunks, rate);
    append_u32_le(&chunks, 4u * rate);
    append_u16_le(&chunks, 4);
    append_u16_le(&chunks, 32);
    append_u16_le(&chunks, 0);"""),
])
edit("frontend/scm_client/fra.py", [(
"""        fmt = struct.pack("<4sIHHIIHH", b"fmt ", 16, 3, 1, self.rate, 4 * self.rate, 4, 32)""",
"""        # 18 bytes: a non-PCM format (3, IEEE float) carries cbSize, 0 here (the gateway's fra_calc.cpp gives sources)
        fmt = struct.pack("<4sIHHIIHHH", b"fmt ", 18, 3, 1, self.rate, 4 * self.rate, 4, 32, 0)"""),
])

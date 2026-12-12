r"""frontend/checks/fra_page_check.js, after sweepharm_page_check.py: the harmonics' fixture with noise floors; the
readout with the 2nd harmonic's floor ("noise"); the key "noise" shown for the sweep and hidden for the stepped method;
the Distortion plot's CSV with the floors' columns. Each replacement must occur exactly once. Argument: the repository
root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "frontend" / "checks" / "fra_page_check.js"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
REP = [
    ("""            freq_hz: [100, 200, 400, 800], thd_dbc: harmonics.length ? [-40, -45, null, null] : [null, null, null, null],
            harmonics, cut: harmonics.length ? [5] : [], filter_corrected: false, message});""",
     """            freq_hz: [100, 200, 400, 800], thd_dbc: harmonics.length ? [-40, -45, null, null] : [null, null, null, null],
            thd_noise_dbc: harmonics.length ? [-50, -51, null, null] : [null, null, null, null], noise_from_ms: 900,
            harmonics, cut: harmonics.length ? [5] : [], filter_corrected: false, message});"""),
    ("""            {k: 2, low_hz: 154, high_hz: 477, offset_ms: -298, dbc: [-41, -46, null, null]},
            {k: 3, low_hz: 154, high_hz: 318, offset_ms: -472, dbc: [-46, -50, null, null]},
            {k: 4, low_hz: 154, high_hz: 239, offset_ms: -596, dbc: [null, null, null, null]},
            {k: 5, low_hz: 154, high_hz: 191, offset_ms: -692, dbc: [null, null, null, null]},""",
     """            {k: 2, low_hz: 154, high_hz: 477, offset_ms: -298, dbc: [-41, -46, null, null], noise_dbc: [-55, -56, null, null]},
            {k: 3, low_hz: 154, high_hz: 318, offset_ms: -472, dbc: [-46, -50, null, null], noise_dbc: [-52, -54, null, null]},
            {k: 4, low_hz: 154, high_hz: 239, offset_ms: -596, dbc: [null, null, null, null], noise_dbc: [null, null, null, null]},
            {k: 5, low_hz: 154, high_hz: 191, offset_ms: -692, dbc: [null, null, null, null], noise_dbc: [null, null, null, null]},"""),
    ("""        check(`  the readout at 100 Hz on the harmonics' frequencies (1 = THD -40.00, 2nd -41.00, 3rd -46.00; "${readout}")`,
              /^100\\.0 Hz, THD -40\\.00, 2nd -41\\.00, 3rd -46\\.00/.test(readout) ? 1 : 0, 1, 0);""",
     """        check(`  the readout at 100 Hz on the harmonics' frequencies (1 = THD -40.00, 2nd -41.00, 3rd -46.00; "${readout}")`,
              /^100\\.0 Hz, THD -40\\.00, 2nd -41\\.00, 3rd -46\\.00/.test(readout) ? 1 : 0, 1, 0);
        check(`  and the 2nd harmonic's noise floor (1 = noise -55.00; "${readout}")`, / noise -55\\.00 dBc$/.test(readout) ? 1 : 0,
              1, 0);
        check("  the key \\"noise\\" shown (1 = shown)", $("dist-noise-key").hidden ? 0 : 1, 1, 0);"""),
    ("""        checkText("the CSV's header", lines[0] || "", "frequency_hz,thd_dbc,hd2_dbc,hd3_dbc,hd4_dbc,hd5_dbc");
        checkText("  its first row, empty where not read", lines[1] || "", "100,-40,-41,-46,,");""",
     """        checkText("the CSV's header", lines[0] || "", "frequency_hz,thd_dbc,hd2_dbc,hd3_dbc,hd4_dbc,hd5_dbc," +
                  "thd_noise_dbc,hd2_noise_dbc,hd3_noise_dbc,hd4_noise_dbc,hd5_noise_dbc");
        checkText("  its first row, empty where not read", lines[1] || "", "100,-40,-41,-46,,,-50,-55,-52,,");"""),
    ("""        check("the stepped method: the sweep's Save CSV and line hidden (1 = hidden)",
              $("dist-csv").hidden && $("dist-note").hidden ? 1 : 0, 1, 0);""",
     """        check("the stepped method: the sweep's Save CSV, line and key \\"noise\\" hidden (1 = hidden)",
              $("dist-csv").hidden && $("dist-note").hidden && $("dist-noise-key").hidden ? 1 : 0, 1, 0);"""),
]
for a, b in REP:
    if s.count(a) != 1:
        raise SystemExit(f"not found once: {a[:70]!r}")
    s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", p)

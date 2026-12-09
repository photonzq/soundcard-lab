"""The FRA on the filtered input (interfaces.md, Section 20.4), three corrections in frontend/gateway.py:
  - the impulse response's gated spectrum is divided by the filter's response, as the stepped sine's result is
    (H_response / H_reference, frozen when the impulse arrives); the impulse itself stays as measured;
  - the THD row follows the corrected harmonics: the corrected 2nd to 4th replace the measured ones in its sum (the
    5th, which the result does not keep, stays as measured), after the filter's and the calibration's corrections;
  - with Normalize at 1 kHz the corrections divide out relative to 1 kHz, so that the 1 kHz point stays 0 dB and 0
    degrees (the filter's ratio over its value at 1 kHz, and likewise the calibration's equaliser).
Run once on the state before the change; it stops at the first anchor that is not found exactly once.

    python fix_fra_filtered.py <repository root>
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "frontend" / "gateway.py"
s = P.read_text(encoding="utf-8").replace("\r\n", "\n")


def sub(a, b):
    global s
    assert s.count(a) == 1, (a[:80], s.count(a))
    s = s.replace(a, b)


sub('''                rows = np.array(result.values, dtype=float)
                filtered = bool(result.flag_set & L.RESF_FILTERED)
                if filtered:
                    rows = self._fra_unfilter(rows, int(response), int(ref))
                rows = self.calibration.fra_correct(rows, int(response), int(ref), filtered)  # Section 22.2
''', '''                rows = np.array(result.values, dtype=float)
                measured = rows.copy()
                filtered = bool(result.flag_set & L.RESF_FILTERED)
                if filtered:
                    rows = self._fra_unfilter(rows, int(response), int(ref), bool(normalized))
                corrected = self.calibration.fra_correct(rows, int(response), int(ref), filtered)  # Section 22.2
                if normalized and corrected is not rows:  # the equaliser's part relative to 1 kHz, as the result's
                    corrected = _renormalize(corrected, self.calibration.eq_response(int(response), [1000.0])[0]
                                             / (self.calibration.eq_response(int(ref), [1000.0])[0] if int(ref) >= 0
                                                else 1.0))
                rows = _thd_follows(measured, corrected)
''')
sub('''                    self.impulse = ImpulseResponse(captured)
                    self.impulse.filtered = bool(captured.flag_set & L.RESF_FILTERED)  # its gate needs no equaliser
''', '''                    self.impulse = ImpulseResponse(captured)
                    self.impulse.filtered = bool(captured.flag_set & L.RESF_FILTERED)  # its gate needs no equaliser
                    # on the filtered input its gated spectrum is divided by the filter's response as it was set for
                    # this measurement (Section 20.4), so a later change of the filter does not change the result
                    self.impulse.unfilter = (self._filter_ratio(int(self.impulse.response), int(self.impulse.reference))
                                             if self.impulse.filtered else None)
''')
sub('''            if "error" not in result:  # on the raw input, the equaliser's ratio as for the stepped sine (Section 22.2)
                result = self.calibration.gate_correct(result, getattr(impulse, "filtered", False))
''', '''            if "error" not in result and getattr(impulse, "unfilter", None) is not None:
                result = _gate_divide(result, impulse.unfilter)  # the filtered input's own filter (Section 20.4)
            if "error" not in result:  # on the raw input, the equaliser's ratio as for the stepped sine (Section 22.2)
                result = self.calibration.gate_correct(result, getattr(impulse, "filtered", False))
''')
sub('''    def _fra_unfilter(self, rows, response, ref):
        """An FRA result measured on the filtered input, divided by the filter's known response (Section 20.4):
        H1 and H2 by H_response / H_reference (H_reference = 1 against the generator), the harmonics' levels relative
        to the fundamental by |H(f)| / |H(k f)|. THD+N stays as measured, since its harmonics are not kept apart."""
        f = rows[0]
        ok = np.isfinite(f) & (f > 0)
        fv = np.where(ok, f, 1.0)
        hr = self._filter_correction(response, fv)
        hq = self._filter_correction(ref, fv) if ref >= 0 else np.ones_like(hr)
        h = hr / hq
''', '''    def _filter_ratio(self, response, ref):
        """H_response / H_reference of the input filter as it is set now (H_reference = 1 against the generator), as a
        function of the frequency, for a result measured on the filtered input."""
        d_resp, d_ref, fs = self.filt_design.get(response), self.filt_design.get(ref) if ref >= 0 else None, self.filt_fs

        def ratio(f):
            f = np.atleast_1d(np.asarray(f, dtype=float))
            hr = IF.response(d_resp, f, fs) if d_resp is not None and fs > 0 else np.ones(f.shape, dtype=complex)
            hq = IF.response(d_ref, f, fs) if d_ref is not None and fs > 0 else np.ones(f.shape, dtype=complex)
            return hr / hq
        return ratio

    def _fra_unfilter(self, rows, response, ref, normalized=False):
        """An FRA result measured on the filtered input, divided by the filter's known response (Section 20.4):
        H1 and H2 by H_response / H_reference (H_reference = 1 against the generator), relative to its value at 1 kHz
        when the result is normalized there; the harmonics' levels relative to the fundamental by |H(f)| / |H(k f)|.
        The THD row follows the corrected harmonics afterwards (_thd_follows)."""
        f = rows[0]
        ok = np.isfinite(f) & (f > 0)
        fv = np.where(ok, f, 1.0)
        hr = self._filter_correction(response, fv)
        hq = self._filter_correction(ref, fv) if ref >= 0 else np.ones_like(hr)
        h = hr / hq
        if normalized:  # the result is H(f) / H(1 kHz): the filter's part divides out as H_f(f) / H_f(1 kHz)
            h = h / self._filter_ratio(response, ref)(1000.0)[0]
''')
sub('''    async def _fra_message(self, m):
''', '''    async def _fra_message(self, m):
''')
# module-level helpers, before the Gateway class
sub('''class Gateway:''', '''def _thd_follows(measured, corrected):
    """Row 6 of an FRA result (THD, dB) after rows 7 to 9 (HD2 to HD4, dBc) were corrected for a filter or an
    equaliser: in the sum of the harmonics' power ratios, 10^(THD/10) = sum over k of 10^(HD_k/10), the corrected 2nd
    to 4th replace the measured ones; the 5th harmonic, which the result does not keep apart, stays as measured."""
    out = np.array(corrected, dtype=float)
    if out.shape[0] <= 9:
        return out
    thd = np.asarray(measured[6], dtype=float)
    p = np.power(10.0, thd / 10.0)
    changed = np.zeros(thd.shape, dtype=bool)
    for r in (7, 8, 9):
        a, b = np.asarray(measured[r], dtype=float), out[r]
        ok = np.isfinite(a) & np.isfinite(b)
        p = np.where(ok, p - np.power(10.0, a / 10.0) + np.power(10.0, b / 10.0), p)
        changed |= ok & (a != b)
    p = np.maximum(p, 1e-20)  # float32 rounding of the rows can leave a tiny negative rest
    out[6] = np.where(np.isfinite(thd) & changed, 10.0 * np.log10(p), out[6])
    return out


def _renormalize(rows, h1k):
    """An FRA result's H1 and H2 rows divided by a correction's value at 1 kHz, so that a result normalized there keeps
    0 dB and 0 degrees at 1 kHz after the correction."""
    out = np.array(rows, dtype=float)
    db, deg = 20.0 * math.log10(max(abs(h1k), 1e-300)), math.degrees(np.angle(h1k))
    for g_row, p_row in ((1, 2), (3, 4)):
        if p_row < out.shape[0]:
            out[g_row] = out[g_row] - db
            out[p_row] = (out[p_row] - deg + 180.0) % 360.0 - 180.0
    return out


def _gate_divide(result, ratio):
    """A gated response of the swept measurement's impulse divided by H(f) (the filtered input's filter): the gain row
    by |H| in dB, the wrapped and the unwrapped phase by its angle."""
    f = np.asarray(result["rows"][0], dtype=float)
    h = ratio(f)
    db = 20.0 * np.log10(np.maximum(np.abs(h), 1e-300))
    deg = np.degrees(np.angle(h))

    def shift(row, wrap):
        return [None if v is None else float((v - d + 180.0) % 360.0 - 180.0) if wrap else float(v - d)
                for v, d in zip(row, deg)]
    rows = [result["rows"][0], (np.asarray(result["rows"][1], dtype=float) - db).tolist(), shift(result["rows"][2], True)]
    return {**result, "rows": rows, "unwrapped_phase_deg": shift(result["unwrapped_phase_deg"], False),
            "filter_corrected": True}


class Gateway:''')
P.write_text(s, encoding="utf-8", newline="\n")
print("done")

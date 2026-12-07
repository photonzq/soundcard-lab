# Detector-side facts for an audio-interface MCA: resolution, long shaping, temperature coefficients (read 2026-12-07)

Research record, kept unchanged except that local paths now point at the copies kept in this
project (sources/detectors/ for documents, scripts_archive/research_helpers/detectors/ for scripts). Every number comes
from a page rendered and read as an image unless marked "read off plot", "derived here" (arithmetic in this record),
"secondary", "search snippet only" or "(unverified background)".

**Access caveat.** amptek.com answered every request with HTTP 429. Amptek's own PDFs were taken as byte copies from
the Internet Archive (`https://web.archive.org/web/2026id_/<original amptek URL>`), a public mirror; each Amptek file's
own PDF creation date is given. Hitachi Vortex pages, Annual Reviews (Radeka 1988) and directindustry refused with 403
and were not used.

## 1. Gamma detectors: resolution and decay time

| Detector | FWHM at 662 keV | FWHM at 1332 keV | Decay time | Source |
|---|---|---|---|---|
| NaI(Tl) | 7.0 % (3"×3"); 7 % (comparison column); 1"×1" commercial 7 % | 5.4 % (3"×3"); 5 % | 250 ns (Luxium); 230 ns (Scionix, BNC); effective ≈230 ns at 25 °C, ≈400 ns at 0 °C, ≈600 ns at −25 °C (read off plot) | Luxium LaBr Performance Summary Table 1 p.5 (table shifted one row; checked against Fig. 6); Hellma/Scionix SCINT2017 poster Tables 1–2; Hawrami et al. arXiv:2106.10403 abstract; Luxium NaI sheet (04-23) p.1 table and Fig. 3 |
| CsI(Tl) | about 6 % "usually achievable" with a PMT (citing its ref. [11]); 7.2 % commercial 12.5×12.5×25 mm³ on an onsemi SiPM; 4.8–4.9 % best lab crystals | not found | 1000 ns (Luxium); 0.6 µs plus 3.4 µs (BNC book, secondary); 778 ns (76 %) plus 4.1 µs (24 %) measured | Hawrami et al. arXiv:2106.10403 pp.1, 3–5; Luxium brochure table p.5 |
| CsI(Na) | numeric value not verified ("good energy resolution"); light output 85 % of NaI(Tl) | not found | 630 ns | Luxium brochure p.5; Saint-Gobain CsI sheet (06-18) p.2 |
| BGO | 9.7 % (3"×3"); BNC book 10–12 % (secondary) | not found | 300 ns | Saint-Gobain BGO sheet (06-18) Fig. 2 p.2 |
| LaBr3:Ce | 2.6 % premium, below 3.0 % production; 2.9 % for 3"×3" | 2.1 % (3"×3") | 16 ns | Luxium La sheet (04-23) p.1; Performance Summary Table 1 |
| LaBr3:Ce,Sr | 2.2 % | not given | 25 ns | Luxium La sheet p.1 (cites Alekhin et al., APL 102, 161915, doi:10.1063/1.4803440) |
| CeBr3 | 3.8–4.0 %; BNC 4 % | 2.8 % (Scionix poster); 3 % (BNC) | 18–20 ns; BNC 18–25 ns | SCINT2017 #211 poster (21 Sept 2017) Tables 1–2; BNC CeBr3 page |
| GAGG:Ce | 7, 6, 5 % for F, T, HL grades (5×5×5 mm); 8.3 % for a 12×12 array; 4.73–5.11 % on SDDs at 0 °C | about 8 % at 1173 keV (array) | 50, 90, 150 ns | Epic Crystal GAGG sheet (2024-04); Dilillo et al., Exp. Astron. 58 (2024), doi:10.1007/s10686-024-09958-4, Table 2 p.8 |
| CLLBC | 3.2 % typical, below 3.5 %; Scionix "around 3 %" | not found | 120 and 500 ns (average about 150 ns) | BNC CLLBC page; Scionix page |
| CLLB (Luxium) | below 4.0 % | not found | 180 ns (61 %) plus 1080 ns (39 %) | Luxium CLLB sheet (2018) |
| CZT (Kromek GR1, 10 mm cube) | below 2.5 % standard, below 2.0 % "+" | not found | charge-collection limited | Kromek GR1 brochure SPF-DOC-1208 Rev16 (2023-01-09) p.7 |
| CdTe (Amptek 3×3×1 mm, 2006, 3 µs shaping, rise-time discrimination) | 5.9 keV FWHM (0.9 %); 600 eV at 59.5 keV; 850 eV at 122 keV | 4.17 keV at 1.17 MeV | signal rise up to 300 ns (2018 manual) | XR-100T-CdTe sheet (May 2006) pp.1, 4; XR-100CdTe manual B2 (2018) p.6 |
| HPGe coaxial | 1.72 keV (Amptek DP5 with a 4×4 cm Canberra coax) | 1.7–1.8 keV maximum at 6 µs shaping and 1 kcps; 2.19 keV with the DP5 | 5–95 % rise 250–750 ns (BEGe, read off plot) | Ortec SGD-GEM guide (2025) p.11; Amptek AN-DPP-003 Table 1 p.3; Salathe and Kihm Fig. 4 |
| HPGe BEGe (762 g) | about 1.1–1.2 keV (read off plot) | 1.61–1.71 keV | — | Salathe and Kihm, NIM A 808 (2016) 150, doi:10.1016/j.nima.2015.11.051 (arXiv:1504.02039) Figs. 5–6 |

Shaping: Luxium says the small pulse-height difference between 1 µs and 12 µs shaping "does not affect energy
resolution" near room temperature (NaI sheet p.1). CsI(Tl)'s slow component (3.4–4.1 µs, about 24 %) is the only decay
listed that is not negligible next to a 10–100 µs trapezoid.

## 2. Temperature coefficients near room temperature

| Quantity | Value | Conditions | Source |
|---|---|---|---|
| NaI(Tl) light output | −0.3 %/°C | table, 25–50 °C | Luxium brochure p.5 (table revised May 2018); NaI sheet p.1 |
| NaI(Tl), from the plot | 12 µs shaping: about −0.04 %/°C (0–25 °C), −0.14 %/°C (25–50 °C); 1 µs: about 0 (25–40 °C), +0.16 %/°C (0–25 °C); both about −0.16 %/°C (50–100 °C) (read off plot) | two shaping times | NaI sheet Fig. 2 p.2 |
| NaI(Tl), second plot | −0.28 %/°C (25–50 °C) (read off plot) | PMT at constant temperature | LaBr Performance Summary Fig. 7 p.7 |
| CsI(Tl) | +0.01 %/°C (table); plot peaks at 25–30 °C, about −0.35 %/°C (30–60 °C), +0.5 %/°C below 0 °C (read off plot) | | Luxium table; Saint-Gobain CsI sheet Fig. 2 |
| CsI(Na) | −0.05 %/°C; about 0 near 25–30 °C | | Luxium table; CsI sheet p.2 |
| BGO | −1.2 %/°C | 1 and 12 µs shaping | BGO sheet p.2, Fig. 3 |
| LaBr3:Ce and :Ce,Sr | 0 %/°C (table, 25–50 °C); within about ±1.5 % from −40 to +60 °C (read off plot) | | Luxium table; La sheet Fig. 2 |
| CeBr3 | no primary number; Scionix "significantly less" dependent; BNC table (secondary) 1.10, 1.00, 0.95 at 0, 20, 40 °C | | Scionix web; BNC book ch. 7 Table 7.1 |
| GAGG:Ce | median light output 9.4 % higher at −20 °C than +20 °C, about −0.23 %/°C (derived here) | 312 crystals, SDD readout | Dilillo et al. 2024 p.8 |
| PMT anode sensitivity, bialkali | about −0.4 %/°C (300–550 nm); low-noise bialkali about −0.2 to −0.25 %/°C (read off Fig. 13-1); gain coefficient negative and "virtually" independent of wavelength and voltage | | Hamamatsu PMT Handbook 4th ed., §13.1.1, p.246 |
| PMT gain vs high voltage | gain ∝ V^(kn), k = 0.7–0.8 (pp.48–49, Eq. 4-9); n = 10 gives 7–8 × ΔV/V; with a ±0.05 %/°C supply, about ±0.35–0.4 %/°C (derived here) | | Handbook pp.48–49, Table 5-1 p.114 |
| SiPM Hamamatsu S13360 | 54 mV/°C; gain drift at fixed bias about 1.8 %/°C at Vov = 3 V, 1.1 %/°C at 5 V (derived here, M ∝ Vov) | | KAPD1052E07 (Jul 2025) p.3 |
| SiPM Hamamatsu S14160 | 34 mV/°C at Vov = 2.7 V, about 1.26 %/°C (derived here) | | KAPD1064E04 (Nov 2024) p.2 |
| SiPM onsemi J-series | 21.5 mV/°C; gain drift −0.72 %/°C at 2.5 V, −0.33 %/°C at 6 V; with PDE and crosstalk changes the photopeak moves about −1.0 %/°C at 2.5 V (derived here) | | MICROJ-SERIES/D Rev 9 (Oct 2026) pp.1–2 |
| SiPM onsemi C-series | 21.5 mV/°C; gain −0.8 %/°C (Note 10) | | MICROC-SERIES/D Rev 9 (Feb 2022) p.4 |
| SiPM Broadcom NUV-HD AFBR-S4N44C013 | 26 mV/K; about 0.69 %/K at G = 1.6×10⁶, 0.30 %/K at 3.3×10⁶ (derived here) | | DS103 p.4 |
| Packaged NaI(Tl) + SiPM (Saint-Gobain 2"×2") | "< ±10 % across −20 °C to +50 °C" with built-in gain stabilisation; resolution ≤7.5–9.5 % | | SiPM FAQ (06-21) pp.1–2 |
| Silicon pair-creation energy | Mn-Kα peak shifts +0.6 eV/K, about +1×10⁻⁴ /K, at 130–200 K | | Wünschek et al. arXiv:1103.2254 p.10, Fig. 6 |
| SDD + ASIC channel gain | about 1 % between +20 and −20 °C, about 250 ppm/°C (derived here) | | Dilillo et al. 2024 p.8 |
| C0G feedback capacitor | 0 ± 30 ppm/°C (−55 to +125 °C); typical curve about −17 ppm/°C (read off plot) | | KEMET MLCC application notes, Table 1 and Fig. 3 p.3 |
| Preamplifier and processor gain | below 20 ppm/°C typical (Amptek XR-100CR, XR-100SDD, FAST SDD, DP5); ≤ ±50 ppm/°C (0–50 °C) and ≤ ±0.01 % per 24 h (Mirion iPA, HPGe) | | Amptek spec sheets p.2; Mirion SPC-230-EN-A (02/2022) p.3 |

The table's −0.3 %/°C for NaI(Tl) disagrees with Luxium's own 12 µs curve near 25 °C. Summary: scintillator chains
drift roughly 0.1–1.2 %/°C (scintillator plus PMT) near room temperature, up to about 1–2 %/°C with an uncompensated
SiPM; semiconductor chains roughly 20–50 ppm/°C (preamplifier) plus about 100 ppm/K (silicon pair energy).

## 3. XRF detectors versus peaking time

**Amptek Si-PIN, 6 mm² × 500 µm** (XR-100CR sheet, PDF 2011-09-02, p.1 plots, read off plot):

| Peaking time | FWHM at 5.9 keV | Maximum output rate (at input rate) |
|---|---|---|
| 0.8 µs | ≈255 eV | ≈180 kcps (≈400–500 kcps) |
| 2.4 µs | ≈222 eV | ≈60 kcps |
| 4.8 µs | ≈187 eV | ≈32 kcps |
| 9.6 µs | ≈161 eV | ≈16 kcps (≈40 kcps) |
| 25.6 µs | ≈149 eV (headline spectrum 145 eV) | ≈6 kcps (≈18 kcps) |

At 32 µs: guaranteed 145–165 eV (2011 guide p.3), 139–159 eV (2022 guide B2 p.4); 13 mm² 180–205 eV, 25 mm² 190–225 eV.
At 30–100 µs, full cooling (2016 SDD application note p.3, read off plot): 6 mm² ≈146 eV and flat; 25 mm² ≈196 eV at
100 µs.

**Amptek SDD, 25 mm²** (XR-100SDD sheet 2013, Figs. 2–4, read off plot): about 230, 199, 172, 149, 145, 139 and 134 eV
at 0.2, 0.4, 0.8, 1.6, 2.4, 4.8 and 9.6 µs, ≈129 eV from 12–19 µs; about 6.5 kcps maximum at 25.6 µs, 18 kcps at
9.6 µs. Older "SuperSDD" (2016 note): ≈154 eV at 1 µs, ≈133 eV from 10–30 µs, ≈137 eV at 100 µs.

**Amptek FAST SDD, 25 mm²** (2017 spec p.3): 124 eV at 4 µs, 126 eV at 1 µs, 139 eV at 0.2 µs, 160 eV at 0.05 µs; "At a
Tpeak of 9.6 microseconds … output count rate at 50% dead time is 18 kcps". 2022 guide: 122–129 eV at 4 µs (25 mm²),
123–135 eV (70 mm²); its plot to 30 µs is flat at about 131 eV beyond about 5 µs (read off plot; the frame appears offset
from its 120 eV label, so absolute values are uncertain by several eV).

**Amptek CdTe, 25 mm²** (2018 manual pp.6, 10): below 1.5 keV (1.2 keV typical) at 122 keV, below 0.8 keV at 59.5 keV, at
Tpk = 2.4 µs, flat top 0.4 µs, 700 V, 230 K; maximum input rate about 50 kcps. Electronic noise of a 5×5×1 mm³ crystal at
230 K about 0.94, 0.62, 0.43, 0.33, 0.31 keV FWHM at 0.2, 1, 2, 4, 5.6–8 µs (read off plot; axis says "eV", magnitudes
mean keV). No data beyond 8 µs.

**KETEK VITUS** (2025 product information): H7–H50 ≤129 eV (optimum 1 µs at full cooling), 121 eV at 4 µs; plot 0.1–8 µs:
CSA version about 122.5 eV near 1.5 µs rising to about 124 eV at 8 µs; conventional ASIC version about 125.5 eV at 3 µs,
about 128 eV at 8 µs (read off plot).

**Hitachi Vortex-60EX/EM** (search snippet only; 403): 124–138 eV at 1 µs, 130–139 eV at 0.5 µs, 135–148 eV at 0.25 µs.
Nothing for Moxtek or Rayspec.

**Noise components, Amptek 13 mm² Si-PIN at 220 K** (2016 note Fig. 9 p.10, read off plot): total about 258 eV at 5 µs,
215 eV at 10 µs, about 190 eV from 50–95 µs; series about 190 eV at 5 µs falling to 42 eV at 100 µs; 1/f about 145 eV,
constant, setting the floor; parallel about 10 eV at 10 µs rising to 30 eV at 100 µs; Fano about 110 eV. Text (p.9):
parallel noise negligible at 220 K "but not at 250 K"; series noise dominates below about 9 µs.

**Uncooled versus cooled SDD** (Bertuccio et al., IEEE TNS 63 (2016) 400, doi:10.1109/TNS.2015.2513602, Table II p.404):
148 eV at +30 °C (optimum 0.8 µs), 136 eV at +20 °C (1.4 µs), 129 eV at 0 °C (4.8 µs), 123.7 eV at −30 °C (19.2 µs). At
+20 °C leakage 3.8 pA; pulser width about 160 eV at 20 µs (Fig. 10, read off plot).

Beyond ~10 µs: series noise falls as τ^(−1/2), 1/f stays constant, leakage shot noise rises as τ^(1/2) and grows
steeply with temperature; cooled Si-PIN still improves slowly to 30–100 µs, cooled SDDs are flat, uncooled detectors get
worse beyond 1–5 µs.

## 4. Shaping noise formulas

General form (bilateral densities; a white series voltage density, b white parallel current density (b = qI for shot
noise), a_f the 1/f coefficient, C the input capacitance, τ the rise/peaking time):
$ENC^2 = a C^2 A_1/\tau + 2\pi a_f C^2 A_2 + b A_3 \tau$ — Eqs. (3)–(6), p.18 of arXiv:1304.5477, attributed to Bertuccio
and Pullia (1993) and Gatti et al. (1990). Shape factors for a weighting function w(t) of peak 1:
$A_1 = \tau\int w'^2\,dt$, $A_3 = \frac{1}{\tau}\int w^2\,dt$, $A_2 = \frac{1}{\pi}\int_0^\infty \omega |W(\omega)|^2\, d\omega$.
Trapezoid (derived here), rise τ, flat top τ_f, ρ = τ_f/τ: $A_1 = 2$, $A_3 = 2/3 + \rho$,
$\pi A_2 = (2+\rho)^2\ln(2+\rho) + \rho^2\ln\rho - 2(1+\rho)^2\ln(1+\rho)$; checked numerically: 0.883, 0.961, 1.057,
1.187, 1.382, 1.648 for ρ = 0, 0.1, 0.25, 0.5, 1, 2; at ρ = 1 this reproduces the "2.00, 1.38, 1.67" footnote on p.18 of
arXiv:1304.5477. Noise corner $\tau_{opt} = C\sqrt{a A_1/(b A_3)}$; with I = 3.8 pA and τ = 20 µs (triangle), ENC ≈ 18 e⁻,
matching Bertuccio's Fig. 10 (derived here).
Amptek's versions: the SDD note (p.9) gives the triangle form $ENC^2 = 2qI\cdot\tfrac{2}{3}\tau + e_{pink}^2 C^2 + \frac{4kT}{(2/3)g_m}\, C^2\, \frac{2}{\tau}$;
the DP5 HPGe note (p.2) tabulates the trapezoid parallel index as 2/3·T_P + T_F. With one-sided densities Amptek's white
terms are twice the first-principles value (a box weighting on shot noise must give qIT); the factor does not move τ_opt.
Primary papers (DOIs confirmed by Crossref; not read: paywalled or 403): Goulding, NIM 100 (1972) 493,
doi:10.1016/0029-554X(72)90828-2; Radeka, Annu. Rev. Nucl. Part. Sci. 38 (1988) 217, doi:10.1146/annurev.ns.38.120188.001245;
Jordanov and Knoll, NIM A 345 (1994) 337, doi:10.1016/0168-9002(94)91011-1; Jordanov et al., NIM A 353 (1994) 261,
doi:10.1016/0168-9002(94)91652-7; Bertuccio and Pullia, Rev. Sci. Instrum. 64 (1993) 3294, doi:10.1063/1.1144293; Gatti,
Manfredi, Sampietro, Speziali, NIM A 297 (1990) 467, doi:10.1016/0168-9002(90)91331-5; Gatti, Sampietro, Manfredi, NIM A
287 (1990) 513, doi:10.1016/0168-9002(90)91571-R; Goulding and Landis, IEEE TNS 29 (1982) 1125,
doi:10.1109/TNS.1982.4336332; Tan et al., IEEE TNS 51 (2004) 1541, doi:10.1109/TNS.2004.832984.
Count rate (derived here): paralysable dead time $T_d \approx 2\tau + \tau_f$, maximum output about $1/(e\,T_d)$; at 25.6 µs
about 6.8 kcps, agreeing with Amptek's curves. The DP5 spec's dead time of "1.05× peaking time" conflicts with its own
throughput curves.

## 5. HPGe at long shaping

BEGe, pseudo-Gaussian shaping (Salathe and Kihm Fig. 5, read off plot): at 1332.5 keV without ballistic-deficit
correction FWHM 2.41, 1.82, 1.69, 1.67, 1.68, 1.71 keV at 3, 6, 10, 12, 16, 20 µs; optimum 12 µs (1.669 keV); with
correction optimum 6 µs (1.612 keV); at 20 µs both 1.71 keV. A 20 µs shaping time is roughly a 44 µs peaking time (DP5
factor 2.2; derived here), so long shaping costs about 3–6 % in FWHM. A flat top longer than the charge collection time
removes ballistic deficit; Amptek found no gain beyond a 0.8 µs flat top (AN-DPP-003 p.3). Ortec SGD-GEM: warranted at
6 µs and 1 kcps; at 2 µs 1.8–2.1 keV at 1 kcps and 2.0–2.2 keV at 30 kcps. DP5 example 85 kcps at 60 % dead time; Mirion
iPA "demonstrated up to 200 000 cps"; at τ = 10–50 µs maximum output about 17–4 kcps (derived here). No data for coaxial
HPGe at ≥20 µs trapezoids.

## 6. Unknowns

No primary light-output tempco for CeBr3, CLLBC or other GAGG grades, no gain-drift data for CZT or CdTe; no 662 keV
resolution for CsI(Na), no 1332 keV values for CsI, LaBr3:Ce,Sr, single GAGG or CLLBC; no breakdown tempco for Broadcom
NUV-MT; Vortex values unverified; no FAST SDD data beyond 30 µs, no CdTe beyond 8 µs; no room-temperature pair-energy
slope for silicon (Lowe and Sareen doi:10.1016/j.nima.2007.03.020 and Mazziotta doi:10.1016/j.nima.2007.10.043 paywalled);
no coaxial HPGe at long trapezoids; CdTe pair energy 4.43 eV (2006 sheet p.2) but no tempco.

## 7. Sources (local copies in sources/detectors/)

- amptek/ (Internet Archive copies; PDF dates): understanding-amptek-silicon-drift-detectors (2016-02-24); xr100--sipin-specs
  (2011); xr-100sdd-specs (2013); fastsdd-25mm2-specs and fastsdd-70mm2-specs (2017); amptek-detector-selection-guide (B2,
  2022); sdd-vs-pin (2009); dp5-germanium-detectors (AN-DPP-003 Rev A2, 2011); dp5-digital-pulse-processor-specifications
  (2010/2014); xr100-cdte-user-manual-b2 (2018) and xr100cdte-specs; not used: cdte-and-czt-app-note, improved_resolution,
  px5_hpge-specs, thermal-properties-of-amptek-hybrid-amplifiers.
- CdTe_Detector.pdf: the May 2006 Amptek sheet (Universität des Saarlandes copy).
- lux/: Luxium brochure (2024); NaI and La sheets (04-23); CsI and BGO sheets (Saint-Gobain, 06-18); CLLB sheet (2018);
  LaBr Performance Summary; SiPM FAQ (06-21).
- scint/: SCINT2017_211 poster (indico.cern.ch); Epic GAGG sheet; GR1 brochure; arXiv 2106.10403 and 2410.06056; Drozdowski
  et al. 2008 CeBr3 paper (no usable temperature data).
- sipm/: Hamamatsu, onsemi and Broadcom data sheets. pmt/PMT_handbook_v4E.pdf. cap/kemet_leaded_P54.pdf.
- hpge/: arXiv 1504.02039; safeguards-gem (sii.co.jp copy); mirion_spc-230-en-a-ipa; 2ultlege (Canberra 1998).
- si/arxiv_1103.2254.pdf; enc/: arXiv 2201.01698 and 1304.5477; xrf/: KETEK VITUS product information.
- HTML pages read through the fetch tool: Scionix crystal page, BNC CeBr3, BNC CLLBC, BNC book chapters 3 and 7.
- Scripts (scripts_archive/research_helpers/detectors/): render.py, findtext.py, wayback_get.sh, crossref_check.py
  (generic User-Agent, no e-mail), trapezoid_shape_factors.py, amptek_cdx.txt (archive index list).

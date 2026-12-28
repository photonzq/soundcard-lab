# performance_review.md, "A table for the dB conversion would save little...": whether MSVC vectorises the engine's dB
# loop (publish_spectrum in engine/src/live.cpp), compiled with /O2 /arch:AVX2 and the vectoriser's report
# (/Qvec-report:2), to assembly only, nothing run. Three files: the loop as written (a ternary for the floor), the loop
# branch-free (fmax), and log10, log and fmax alone. Results with MSVC 19.52: the engine's loop is not vectorised under
# /fp:precise or /fp:fast (reasons 1102 and 1100; 1102 again branch-free); a plain log10 or log loop is vectorised
# under /fp:fast, calling __vdecl_log104 and __vdecl_log4, and not under /fp:precise (reason 1200).
#
#     powershell -File vector_log_probe.ps1 -Dir <an empty scratch folder>
param([Parameter(Mandatory)] [string] $Dir)
$vs = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -property installationPath
New-Item -ItemType Directory -Force $Dir | Out-Null
@'
#include <cmath>
#include <cstdint>
// the shape of publish_spectrum in engine/src/live.cpp
void to_db(const double* bins, float* v, uint32_t n) {
    for (uint32_t i = 0; i < n; ++i) {
        double p = 2.0 * bins[i];
        v[i] = static_cast<float>(p > 1e-30 ? 10.0 * std::log10(p) : -300.0);
    }
}
'@ | Set-Content -Encoding ascii "$Dir\db.cpp"
@'
#include <cmath>
#include <cstdint>
// the branch-free form: fmax keeps the floor at 1e-30 (10 log10 = -300) and takes a NaN to it, as the ternary does
void to_db_f(const double* bins, float* v, uint32_t n) {
    for (uint32_t i = 0; i < n; ++i) v[i] = static_cast<float>(10.0 * std::log10(std::fmax(2.0 * bins[i], 1e-30)));
}
void to_db_d(const double* bins, double* v, uint32_t n) {
    for (uint32_t i = 0; i < n; ++i) v[i] = 10.0 * std::log10(std::fmax(2.0 * bins[i], 1e-30));
}
'@ | Set-Content -Encoding ascii "$Dir\db2.cpp"
@'
#include <cmath>
void l10(const double* x, double* v, int n) { for (int i = 0; i < n; ++i) v[i] = std::log10(x[i]); }
void ln(const double* x, double* v, int n) { for (int i = 0; i < n; ++i) v[i] = std::log(x[i]); }
void mx(const double* x, double* v, int n) { for (int i = 0; i < n; ++i) v[i] = std::fmax(x[i], 1e-30); }
'@ | Set-Content -Encoding ascii "$Dir\db3.cpp"
foreach ($src in @("db", "db2", "db3")) {
    foreach ($fp in @("/fp:precise", "/fp:fast")) {
        $out = cmd /c "`"$vs\VC\Auxiliary\Build\vcvars64.bat`" >nul && cd /d `"$Dir`" && cl /nologo /c /O2 /arch:AVX2 $fp /Qvec-report:2 /FAs /Fa`"$src.asm`" $src.cpp" 2>&1
        $calls = Select-String -Path "$Dir\$src.asm" -Pattern "__vdecl_\w+|call\s+(log10|log|fmax)\b" -AllMatches |
            ForEach-Object { $_.Matches.Value } | Group-Object | ForEach-Object { "$($_.Count)x $($_.Name)" }
        "$src $fp : " + (($out | Select-String "loop") -join " | ") + " || calls: " + ($calls -join ", ")
    }
}

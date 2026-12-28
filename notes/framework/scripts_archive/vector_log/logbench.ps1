# Builds logbench.cpp with MSVC (logbench_fast.cpp under /fp:fast, which MSVC needs before it calls its vector log10,
# __vdecl_log102 with SSE2 or __vdecl_log104 with AVX2) at the engine's own level (/O2, baseline x64: SSE2) and with
# /arch:AVX2, and runs each. performance_review.md, the timing of the dB conversion.
#
#     powershell -File logbench.ps1 -Dir <an empty scratch folder>
param([Parameter(Mandatory)] [string] $Dir)
$vs = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -property installationPath
New-Item -ItemType Directory -Force $Dir | Out-Null
Copy-Item "$PSScriptRoot\logbench.cpp", "$PSScriptRoot\logbench_fast.cpp" $Dir
foreach ($isa in @("", "/arch:AVX2")) {
    "== cl /O2 $isa"
    cmd /c "`"$vs\VC\Auxiliary\Build\vcvars64.bat`" >nul && cd /d `"$Dir`" && cl /nologo /O2 /EHsc /std:c++17 $isa /fp:fast /c logbench_fast.cpp /FAs /Fafast.asm && cl /nologo /O2 /EHsc /std:c++17 $isa /fp:precise /FAs /Famain.asm logbench.cpp logbench_fast.obj /Fe:logbench.exe" | Out-Null
    (Select-String -Path "$Dir\fast.asm", "$Dir\main.asm" -Pattern "__vdecl_\w+|call\s+log10\b" -AllMatches |
        ForEach-Object { $_.Matches.Value } | Group-Object | ForEach-Object { "$($_.Count)x $($_.Name)" }) -join ", "
    & "$Dir\logbench.exe"
}

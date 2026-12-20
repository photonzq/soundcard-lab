# Builds crash_abort_probe.cpp with the repository's crash_report.cpp (MSVC, release options) into a folder given as the
# first argument, runs it once per way of ending, and prints for each whether the crash report's "crash: " line appeared
# and the exit code. Run from the repository root:
#   powershell -File notes\framework\scripts_archive\crash_abort\crash_abort_probe.ps1 <out folder>
param([string]$Out = "$env:TEMP\crash_abort_probe")
New-Item -ItemType Directory -Force $Out | Out-Null
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
$vcvars = Join-Path $vs "VC\Auxiliary\Build\vcvars64.bat"
$src = "notes\framework\scripts_archive\crash_abort\crash_abort_probe.cpp"
cmd /c "`"$vcvars`" >nul 2>&1 && cl /nologo /O2 /EHsc /std:c++17 /I engine\src $src engine\src\crash_report.cpp /Fe:$Out\crash_abort_probe.exe /Fo:$Out\ >$Out\build.txt 2>&1"
if (-not (Test-Path "$Out\crash_abort_probe.exe")) { Get-Content "$Out\build.txt"; exit 1 }
# No Windows Error Reporting dialog for the runs
$env:SCM_CRASH_DUMP = $null
foreach ($extra in "", "handlers") {
    if ($extra) { "with a plain SIGABRT handler and an invalid-parameter handler installed:" }
    foreach ($how in "segv", "abort", "noexcept", "thread", "purecall", "invalid") {
        $args_ = if ($extra) { "$how $extra" } else { $how }
        $tag = "$how$extra"
        $p = Start-Process -FilePath "$Out\crash_abort_probe.exe" -ArgumentList $args_ -NoNewWindow -Wait -PassThru `
            -RedirectStandardError "$Out\$tag.err.txt" -RedirectStandardOutput "$Out\$tag.out.txt"
        $err = Get-Content "$Out\$tag.err.txt" -Raw
        $reported = if ($err -match "(?m)^crash: ") { "reported" } else { "NOT reported" }
        $first = ($err -split "`n" | Where-Object { $_ -match "^(crash|probe): .*(ran|exception)" } | Select-Object -First 1)
        "{0,-9} {1,-13} exit 0x{2:X8}  {3}" -f $how, $reported, $p.ExitCode, $first
    }
}

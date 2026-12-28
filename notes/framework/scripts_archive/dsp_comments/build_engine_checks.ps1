# Builds the engine and its diagnostics in the msvc-release preset, as build.ps1 configures and builds them, counts
# the compiler's warnings, and runs the engine diagnostics that build.ps1 -RunChecks runs, printing each one's last
# summary line, the FAIL lines of any that failed, and the list of failures.
# Usage: pwsh -File build_engine_checks.ps1 -Root <repository root>
param([Parameter(Mandatory = $true)][string]$Root)
$ErrorActionPreference = "Stop"
if (-not (Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
    $vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    Import-Module (Join-Path $vs "Common7\Tools\Microsoft.VisualStudio.DevShell.dll")
    $env:PATH = "$(Split-Path $vswhere);$env:PATH"
    Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64" | Out-Null
}
$warnings = 0
Push-Location (Join-Path $Root "engine")
try {
    & cmake --preset msvc-release
    if ($LASTEXITCODE -ne 0) { throw "configure failed ($LASTEXITCODE)" }
    foreach ($t in "all", "diagnostics") {
        Write-Host "== build $t"
        & cmake --build --preset msvc-release --target $t 2>&1 | ForEach-Object {
            $line = "$_"
            if ($line -match ': warning( C\d+)?:') { $warnings++ }
            if ($line -match 'error|warning') { Write-Host $line }
        }
        if ($LASTEXITCODE -ne 0) { throw "building $t failed ($LASTEXITCODE)" }
    }
} finally { Pop-Location }
Write-Host "== compiler warnings: $warnings"
$dir = Join-Path $env:LOCALAPPDATA "soundcard-engine-build\msvc-release"
$failed = @()
foreach ($n in "core_checks", "command_checks", "dsp_checks", "fft_checks", "meters_checks", "pass_checks",
               "zoom_checks", "mod_checks", "asio_core_checks", "platform_checks", "input_controls_checks") {
    $exe = Join-Path $dir "$n.exe"
    if (-not (Test-Path $exe)) { Write-Host "   $n was not built"; $failed += $n; continue }
    $out = & $exe 2>&1 | Out-String
    $ok = $LASTEXITCODE -eq 0
    $summary = ($out -split "`n" | Where-Object { $_ -match 'checks|passed|failed|PASS' } | Select-Object -Last 1)
    Write-Host ("   {0,-24} {1}" -f $n, $(if ($ok) { "ok  $summary".Trim() } else { "FAIL $summary".Trim() }))
    if (-not $ok) {
        $failed += $n
        $out -split "`n" | Where-Object { $_ -match 'FAIL' } | Select-Object -First 40 | ForEach-Object { Write-Host "      $_" }
    }
}
Write-Host "== failed: $($failed.Count) $($failed -join ', ')"

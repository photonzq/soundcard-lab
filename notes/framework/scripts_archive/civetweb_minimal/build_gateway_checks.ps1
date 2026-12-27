# Builds the gateway and every gateway check in the msvc-release preset, as build.ps1 configures and builds them, and
# runs every check program as build.ps1 -RunChecks does (GATEWAY_SOURCE_DIR set), printing each one's last summary
# line and the list of those that failed (framework_plan.md, Section 168: CivetWeb with NO_FILES and NO_FILESYSTEMS).
# Counts the compiler's warnings.
# Usage: pwsh -File build_gateway_checks.ps1 -Root <repository root>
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
Push-Location (Join-Path $Root "gateway")
try {
    & cmake --preset msvc-release
    if ($LASTEXITCODE -ne 0) { throw "configure failed ($LASTEXITCODE)" }
    foreach ($t in "all", "gateway_checks") {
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
$dir = Join-Path $env:LOCALAPPDATA "soundcard-gateway-build\msvc-release"
$env:GATEWAY_SOURCE_DIR = Join-Path $Root "gateway"
$failed = @()
Get-ChildItem $dir -Filter "*_check.exe" | Sort-Object Name | ForEach-Object {
    $out = & $_.FullName 2>&1 | Out-String
    $ok = $LASTEXITCODE -eq 0
    $summary = ($out -split "`n" | Where-Object { $_ -match 'checks|passed|failed' } | Select-Object -Last 1)
    Write-Host ("   {0,-28} {1}" -f $_.BaseName, $(if ($ok) { "ok  $summary".Trim() } else { "FAIL $summary".Trim() }))
    if (-not $ok) {
        $failed += $_.BaseName
        $out -split "`n" | Where-Object { $_ -match '^\s*FAIL' } | Select-Object -First 40 | ForEach-Object { Write-Host "      $_" }
    }
}
Write-Host "== failed: $($failed.Count) $($failed -join ', ')"

# Runs build_checks_windows.cmd (framework_plan.md, Section 182) at below-normal priority, its output into a log file
# beside the build folder, and prints the log's lines that matter: each check program's summary, the timings of the
# cross-spectrum's accumulation, any FAIL or compiler warning, and the exit code.
# Usage: build_checks_windows.ps1 -Repo <repository root> -Build <build folder>
param([Parameter(Mandatory)] [string] $Repo, [Parameter(Mandatory)] [string] $Build)
$ErrorActionPreference = "Stop"
$cmd = Join-Path $Repo "notes\framework\scripts_archive\xspec_simd\build_checks_windows.cmd"
$log = "$Build.log"
$line = "/s /c `"`"$cmd`" `"$Repo`" `"$Build`" > `"$log`" 2>&1`""
$p = Start-Process -FilePath "cmd.exe" -ArgumentList $line -PassThru -WindowStyle Hidden
$p.PriorityClass = "BelowNormal"
$p.WaitForExit()
Get-Content $log | Select-String -Pattern '====|passed|FAIL|warning C|error|cross-spectrum accumulation|checks:|failed' |
    ForEach-Object { $_.Line }
"exit code: $($p.ExitCode); log: $log"

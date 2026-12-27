# Builds the normalized copy (framework_plan.md, Section 164.4) on Windows before its commit: an export of the
# repository's HEAD (git archive) into <Work>\src with this work's changed files laid over it from the working tree,
# the package built there into <Work>\build by instances\build_package_private.cmd (so that the shared build folders are
# not configured from another copy of the sources), then the check programs norm_wav_check and files_check built with
# instances\build_target_private.cmd and run. Each step's output goes to <Work>\logs; the last lines say how each ended.
# The .cmd scripts are copied into <Work> first, since cmd.exe cannot run a script from a path with spaces as given here.
# Usage: windows_norm_run.ps1 -Repo <repository root> -Work <folder without spaces> -Files <path> [<path> ...]
param([Parameter(Mandatory)] [string] $Repo, [Parameter(Mandatory)] [string] $Work,
      [Parameter(Mandatory)] [string[]] $Files)
$ErrorActionPreference = "Stop"
if (Test-Path $Work) { Remove-Item -Recurse -Force $Work }
$src = Join-Path $Work "src"; $build = Join-Path $Work "build"; $logs = Join-Path $Work "logs"
New-Item -ItemType Directory -Force $src, $logs | Out-Null
git -C $Repo archive --format=zip -o "$Work\head.zip" HEAD
Expand-Archive -Path "$Work\head.zip" -DestinationPath $src
Remove-Item "$Work\head.zip"
foreach ($f in $Files) {
    $to = Join-Path $src $f
    New-Item -ItemType Directory -Force (Split-Path $to) | Out-Null
    Copy-Item (Join-Path $Repo $f) $to -Force
}
$scripts = Join-Path $Repo "notes\framework\scripts_archive\instances"
Copy-Item (Join-Path $scripts "build_package_private.cmd"), (Join-Path $scripts "build_target_private.cmd") $Work
function Step([string] $name, [string] $line) {
    $log = Join-Path $logs "$name.log"
    $p = Start-Process -FilePath "cmd.exe" -ArgumentList "/s /c `"$line > `"$log`" 2>&1`"" -NoNewWindow -PassThru -Wait
    Write-Host ("$name exit $($p.ExitCode); warnings " +
                (Select-String -Path $log -Pattern "warning C|warning:" | Measure-Object).Count)
    return $p.ExitCode
}
$code = Step "package" "`"$Work\build_package_private.cmd`" `"$src`" `"$build`""
if ($code -ne 0) { "the package build failed: see $logs\package.log"; exit 1 }
foreach ($t in @("norm_wav_check", "files_check")) {
    $code = Step "build-$t" "`"$Work\build_target_private.cmd`" `"$build`" $t"
    if ($code -ne 0) { "the build of $t failed: see $logs\build-$t.log"; continue }
    $exe = Get-ChildItem $build -Recurse -Filter "$t.exe" | Select-Object -First 1
    $log = Join-Path $logs "$t.log"
    & $exe.FullName *> $log
    "$t exit $LASTEXITCODE; " + (Get-Content $log -Tail 1)
}

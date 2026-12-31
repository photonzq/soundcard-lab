# Runs refresh_package_windows.ps1's own swap lines (from "$aside = Join-Path" to "# the end of the swap", read from the
# script beside this one) on scratch folders, as framework_plan.md Section 38.13 says:
#   1. nothing holds the old build: the new build takes the name, and neither the old one aside nor the unpacked folder
#      is left;
#   2. a process whose current folder is the old build holds it (a hidden cmd.exe /k, which has no child process): the
#      swap stops with its message, the old build is left whole as it was and the new one where it was unpacked;
#   3. that process stopped, by its id (this check started it): the swap run again succeeds;
#   4. the swap as it was before the fix (delete the old folder, then move the new one in) under the same hold: it
#      deletes the old build's files, fails on the folder and leaves the build missing, which is what the fix prevents.
# Prints each check's value and reference, and exits with 1 when any fails. The scratch folders go under TEMP and are
# removed at the end. Usage: refresh_swap_check.ps1 (no arguments)
$ErrorActionPreference = "Stop"
$source = Join-Path $PSScriptRoot "refresh_package_windows.ps1"
$lines = Get-Content $source
$first = ($lines | Select-String -SimpleMatch '$aside = Join-Path $dest' | Select-Object -First 1).LineNumber
$last = ($lines | Select-String -SimpleMatch '# the end of the swap' | Select-Object -First 1).LineNumber
if (-not $first -or -not $last -or $last -le $first) { throw "the swap's lines were not found in $source" }
$swap = [scriptblock]::Create(($lines[($first - 1)..($last - 1)]) -join "`n")
$failed = 0
function Test-Value($name, $value, $reference) {
    $ok = "$value" -eq "$reference"
    if (-not $ok) { $script:failed++ }
    "{0} {1}: value {2}, reference {3}" -f $(if ($ok) { "ok  " } else { "FAIL" }), $name, $value, $reference
}
function New-SwapCase($root) {
    # an old build with files in a folder of its own, and a new build unpacked as the script unpacks it
    $dest = Join-Path $root "build"
    New-Item -ItemType Directory -Force (Join-Path $dest "soundcardlab\bin") | Out-Null
    Set-Content (Join-Path $dest "soundcardlab\VERSION") "old"
    Set-Content (Join-Path $dest "soundcardlab\bin\engine.exe") "old engine"
    $folder = Join-Path $dest "soundcardlab-unpack-test\soundcardlab-9999-test-windows-x64"
    New-Item -ItemType Directory -Force (Join-Path $folder "bin") | Out-Null
    Set-Content (Join-Path $folder "VERSION") "new"
    Set-Content (Join-Path $folder "bin\engine.exe") "new engine"
    return $dest
}
"swap lines {0} to {1} of {2}" -f $first, $last, (Split-Path $source -Leaf)
$root = Join-Path $env:TEMP ("scm-swap-check-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
$holder = $null
try {
    $short = "test"
    # 1. nothing holds the old build
    $dest = New-SwapCase (Join-Path $root "free")
    $target = Join-Path $dest "soundcardlab"; $unpack = Join-Path $dest "soundcardlab-unpack-test"
    $inner = Get-ChildItem $unpack -Directory | Select-Object -First 1
    . $swap
    Test-Value "free: the build's VERSION after the swap" (Get-Content (Join-Path $target "VERSION")) "new"
    Test-Value "free: the new engine in place" (Get-Content (Join-Path $target "bin\engine.exe")) "new engine"
    Test-Value "free: an old build aside left over" (Test-Path (Join-Path $dest "soundcardlab-old-test")) $false
    Test-Value "free: the unpacked folder left over" (Test-Path $unpack) $false

    # 2. a process whose current folder is the old build holds it
    $dest = New-SwapCase (Join-Path $root "held")
    $target = Join-Path $dest "soundcardlab"; $unpack = Join-Path $dest "soundcardlab-unpack-test"
    $inner = Get-ChildItem $unpack -Directory | Select-Object -First 1
    $holder = Start-Process -FilePath cmd.exe -ArgumentList "/k" -WorkingDirectory $target -WindowStyle Hidden -PassThru
    Start-Sleep -Milliseconds 800
    $message = ""
    try { . $swap } catch { $message = $_.Exception.Message }
    Test-Value "held: the swap stopped with its message" ($message -like "*held open by another process*") $true
    Test-Value "held: the old build's VERSION, as it was" (Get-Content (Join-Path $target "VERSION")) "old"
    Test-Value "held: the old build's engine, as it was" (Get-Content (Join-Path $target "bin\engine.exe")) "old engine"
    Test-Value "held: the new build where it was unpacked" (Get-Content (Join-Path $inner.FullName "VERSION")) "new"
    Test-Value "held: nothing renamed aside" (Test-Path (Join-Path $dest "soundcardlab-old-test")) $false

    # 3. the holder stopped (this check's own process, by its id): the swap again
    Stop-Process -Id $holder.Id -Force
    $holder.WaitForExit()
    . $swap
    Test-Value "released: the build's VERSION after the swap" (Get-Content (Join-Path $target "VERSION")) "new"
    Test-Value "released: an old build aside left over" (Test-Path (Join-Path $dest "soundcardlab-old-test")) $false
    Test-Value "released: the unpacked folder left over" (Test-Path $unpack) $false

    # 4. the script's swap before the fix, its two lines as they were, under the same hold: it deletes the old build's
    # files, fails on the folder and leaves the build missing, as on 30 December (Section 38.13)
    $before = { if (Test-Path $target) { Remove-Item -Recurse -Force $target }; Move-Item $inner.FullName $target }
    $dest = New-SwapCase (Join-Path $root "before")
    $target = Join-Path $dest "soundcardlab"; $unpack = Join-Path $dest "soundcardlab-unpack-test"
    $inner = Get-ChildItem $unpack -Directory | Select-Object -First 1
    $holder = Start-Process -FilePath cmd.exe -ArgumentList "/k" -WorkingDirectory $target -WindowStyle Hidden -PassThru
    Start-Sleep -Milliseconds 800
    $message = ""
    try { . $before } catch { $message = $_.Exception.Message }
    Test-Value "before the fix, held: it failed" ($message -ne "") $true
    Test-Value "before the fix, held: the old folder still there" (Test-Path $target) $true
    Test-Value "before the fix, held: its VERSION still there" (Test-Path (Join-Path $target "VERSION")) $false
    Test-Value "before the fix, held: its files left" (@(Get-ChildItem $target -Recurse -Force).Count) 0
    Stop-Process -Id $holder.Id -Force
    $holder.WaitForExit()
} finally {
    if ($holder -and -not $holder.HasExited) { Stop-Process -Id $holder.Id -Force }
    Remove-Item -Recurse -Force $root -ErrorAction SilentlyContinue
}
"{0} checks failed" -f $failed
if ($failed) { exit 1 }

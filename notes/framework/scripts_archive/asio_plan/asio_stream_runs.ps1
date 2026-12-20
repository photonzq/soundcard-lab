# The Windows side of plan Section 110.17 (step 5): the builds, the mutation test of the simulated-driver check, and
# the recorded runs of the ASIO stream on the E2x2. <clone> is the step's clone, <build> its private build folder (the
# presets' LOCALAPPDATA), <scratch> a folder for the saved outputs; records_110_17.py then writes the records from them.
#
#   .\asio_stream_runs.ps1 -Clone <clone> -Build <build> -Scratch <scratch> [-Mutation]
param([string]$Clone, [string]$Build, [string]$Scratch, [switch]$Mutation)

# Visual Studio's developer shell, and the builds: the debug preset with ASIO, the check, and the release folder with
# FFTW and ASIO (configured earlier with ENGINE_WITH_ASIO and ENGINE_WITH_FFTW on and the static runtime).
$vs = 'C:\Program Files\Microsoft Visual Studio\18\Community'
Import-Module "$vs\Common7\Tools\Microsoft.VisualStudio.DevShell.dll"
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64' | Out-Null
$env:LOCALAPPDATA = $Build
Set-Location "$Clone\engine"
cmake --preset msvc-asio-debug
cmake --build --preset msvc-asio-debug
cmake --build --preset msvc-asio-debug --target asio_core_checks asio_stream_check
$rel = "$Build\soundcard-engine-build\fftw-asio-release"
cmake --build $rel
cmake --build $rel --target asio_stream_check asio_core_checks

# The mutation test: two faults put in on purpose (18 instead of 20 valid bits for Int32LSB20, the play position one
# frame late), which the check must report; then the file restored and its time set, so that the build sees it.
if ($Mutation) {
    $src = "$Clone\engine\src\asio_core.cpp"
    Copy-Item $src "$Scratch\asio_core.cpp.keep" -Force
    $t = [IO.File]::ReadAllText($src)
    $t = $t.Replace('case ASIO_T_INT32LSB20: return 20;', 'case ASIO_T_INT32LSB20: return 18;').Replace(
        'const uint64_t play = timed ? n0 - l_out : 0;', 'const uint64_t play = timed ? n0 - l_out + 1 : 0;')
    [IO.File]::WriteAllText($src, $t)
    cmake --build --preset msvc-asio-debug --target asio_core_checks
    & "$Build\soundcard-engine-build\msvc-asio-debug\asio_core_checks.exe" | Select-String -Pattern "FAIL"
    Copy-Item "$Scratch\asio_core.cpp.keep" $src -Force
    (Get-Item $src).LastWriteTime = Get-Date
    cmake --build --preset msvc-asio-debug --target asio_core_checks
    & "$Build\soundcard-engine-build\msvc-asio-debug\asio_core_checks.exe" | Select-Object -Last 1
    return
}

# The recorded runs: three of 3 s on the driver's current rate, outputs silent, and the check's output.
$lines = @()
foreach ($n in 256, 32, 2048) {
    $lines += "=== asio_stream_check --size $n --seconds 3 (release build; outputs silent)"
    $lines += (& "$rel\asio_stream_check.exe" --size $n --seconds 3)
    $lines += "exit code $LASTEXITCODE"
    $lines += ""
}
[IO.File]::WriteAllLines("$Scratch\asio_stream_e2x2.txt", $lines)
$l2 = @("=== asio_core_checks (release build)") + (& "$rel\asio_core_checks.exe") + @("exit code $LASTEXITCODE")
[IO.File]::WriteAllLines("$Scratch\asio_core_checks_output.txt", $l2)

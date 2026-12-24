<#
.SYNOPSIS
Starts the engine and the gateway in this window and opens the page; Ctrl+C or closing the window stops both.

.DESCRIPTION
The engine (engine.exe) and the gateway (gateway.exe) are taken from their preset builds, in
%LOCALAPPDATA%\soundcard-engine-build\<preset> and %LOCALAPPDATA%\soundcard-gateway-build\<preset> (README.md says how
to build them). Both run in this window, so their messages show here and Ctrl+C, or closing the window, reaches both:
each then stops as it does on its own Ctrl+C (the engine ramps its output down, the gateway closes its pages). An
engine that already runs, started elsewhere, is used as it is and left running at the end. The page opens in the
default browser once the gateway answers. The gateway listens on every network interface, so other computers and
phones open the page at this computer's address (the gateway prints them); it asks no password, and -LocalOnly keeps
the page to this computer. The gateway listens on IPv4 alone unless -IPv6 asks for IPv6 as well.

.PARAMETER Port
The gateway's port (default 8765); the page is http://127.0.0.1:<Port>/ on this computer.

.PARAMETER LocalOnly
The page on this computer only (the gateway's --local-only); without it every device on this computer's networks can
open the page and control the instrument.

.PARAMETER IPv6
IPv6 as well as IPv4 (the gateway's --ipv6): on every interface, or with -LocalOnly also http://[::1]:<Port>/.

.PARAMETER NoMdns
No announcement on the network (the gateway's --no-mdns); by default the gateway announces itself by mDNS as
"soundcardlab on HOST", so that http://HOST.local:<Port>/ opens the page.

.PARAMETER MdnsName
The name the gateway announces instead (the gateway's --mdns-name; at most 63 bytes, no dot or backslash).

.PARAMETER Shared
Opens the input and the output in shared mode, so that other programs keep using the devices (the engine's
--capture-shared --render-shared). Without it the engine opens both exclusively, its default.

.PARAMETER EngineArgs
Further options for the engine, as `engine.exe --help` lists them, for example -EngineArgs '--buffer-ms','10'. A
value with spaces, such as a device name, is passed as one argument.

.PARAMETER Preset
The build preset whose programs run (default msvc-release).

.PARAMETER NoBrowser
Does not open the page.

.EXAMPLE
.\start.ps1 -Shared
.\start.ps1 -LocalOnly -EngineArgs '--capture-device','Analog 1/2','--render-device','Playback 1/2','--rate','192000'
#>
param(
    [int]$Port = 8765,
    [switch]$Shared,
    [switch]$LocalOnly,
    [switch]$IPv6,
    [switch]$NoMdns,
    [string]$MdnsName = "",
    [string[]]$EngineArgs = @(),
    [string]$Preset = "msvc-release",
    [switch]$NoBrowser
)
$ErrorActionPreference = "Stop"

$engineExe = Join-Path $env:LOCALAPPDATA "soundcard-engine-build\$Preset\engine.exe"
$gatewayExe = Join-Path $env:LOCALAPPDATA "soundcard-gateway-build\$Preset\gateway.exe"
foreach ($exe in $engineExe, $gatewayExe) {
    if (-not (Test-Path $exe)) { throw "$exe was not found: build it first (README.md, 'Building and starting')." }
}

$engineOptions = @()
if ($Shared) { $engineOptions += "--capture-shared", "--render-shared" }
# Start-Process joins its arguments with spaces and quotes none of them, so a value with a space, such as a device
# name like 'Analog 1/2', is quoted here to reach the engine as one argument; a value already in quotes is kept.
$engineOptions += $EngineArgs | ForEach-Object { if ($_ -match '\s' -and $_ -notmatch '^".*"$') { "`"$_`"" } else { $_ } }

$engine = $null
$other = Get-Process -Name engine -ErrorAction SilentlyContinue | Select-Object -First 1
# fft_wisdom, in a build with FFTW: measures the FFT lengths not yet measured on this computer, once, into the wisdom
# file the engine and the gateway read, and ends at once when all are there (notes/framework/framework_plan.md, Section
# 98); with the engine's --fftw-wisdom FILE into that file, with off not at all.
$wisdomExe = Join-Path (Split-Path $engineExe) "fft_wisdom.exe"
if (-not $other -and (Test-Path $wisdomExe)) {
    $wisdomArgs = @()
    $i = [Array]::IndexOf([string[]]$EngineArgs, "--fftw-wisdom")
    if ($i -ge 0 -and $i + 1 -lt $EngineArgs.Count) { $wisdomArgs = @("--fftw-wisdom", $EngineArgs[$i + 1]) }
    if ($wisdomArgs.Count -eq 0 -or $wisdomArgs[1] -ne "off") { & $wisdomExe @wisdomArgs }
}
if ($other) {
    Write-Host "An engine already runs (process $($other.Id)); the gateway uses it and it is left running."
} elseif ($engineOptions.Count -gt 0) {
    $engine = Start-Process -FilePath $engineExe -ArgumentList $engineOptions -NoNewWindow -PassThru
} else {
    $engine = Start-Process -FilePath $engineExe -NoNewWindow -PassThru
}

# The pages beside this script, whichever checkout the gateway was built from.
$web = Join-Path $PSScriptRoot "frontend\web"
# --port-tries 1: this port or none, since the page is opened on it without asking which program holds it (the
# launcher instead looks for the port its gateway took; framework_plan.md, Section 148).
$gatewayArgs = @("--port", "$Port", "--port-tries", "1", "--web", "`"$web`"")
if ($LocalOnly) { $gatewayArgs += "--local-only" }
if ($IPv6) { $gatewayArgs += "--ipv6" }
if ($NoMdns) { $gatewayArgs += "--no-mdns" }
# quoted, as the device names above, since Start-Process joins the arguments with spaces
if ($MdnsName) { $gatewayArgs += "--mdns-name", "`"$MdnsName`"" }
$gateway = Start-Process -FilePath $gatewayExe -ArgumentList $gatewayArgs -NoNewWindow -PassThru
$page = "http://127.0.0.1:$Port/"
if (-not $NoBrowser) {
    # The page opens once the gateway answers (at most 10 s).
    $deadline = (Get-Date).AddSeconds(10)
    while ((Get-Date) -lt $deadline -and -not $gateway.HasExited) {
        try {
            Invoke-WebRequest -Uri $page -UseBasicParsing -TimeoutSec 1 | Out-Null
            Start-Process $page
            break
        } catch {
            Start-Sleep -Milliseconds 300
        }
    }
}
Write-Host "Page: $page  (Ctrl+C here stops the gateway and the engine.)"

try {
    Wait-Process -Id $gateway.Id
} finally {
    # Ctrl+C or closing the window has reached both programs; give each a few seconds to stop as it does on its own,
    # and end it only if it has not.
    foreach ($p in @($gateway, $engine)) {
        if ($p -and -not $p.HasExited -and -not $p.WaitForExit(5000)) { Stop-Process -Id $p.Id -Force }
    }
}

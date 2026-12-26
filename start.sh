#!/bin/sh
# Starts the engine and the gateway from the Linux preset builds (BUILDING.md), opens the page, and stops both
# together: Ctrl+C, closing the terminal, or either program ending stops both, each as on its own Ctrl+C (the engine
# ramps its output down; the gateway closes its pages). One that has not stopped 10 s later is ended outright. The
# Linux counterpart of start.ps1; a package has its own launcher, soundcardlab.
#
# The engine and the gateway run in a session of their own (setsid), so that the terminal's signals (Ctrl+C's SIGINT,
# SIGHUP when the terminal closes) reach this script alone, which sends each program SIGINT, the signal both stop on.
# An engine that already runs for this user is used as it is and left running. If this script is itself ended with
# SIGKILL, the programs keep running: stop them with Ctrl+C in a new run of this script, or kill -INT their processes.
#
#   ./start.sh [--shared] [--port 8765] [--local-only | --host 0.0.0.0] [--ipv6] [--no-browser]
#              [--no-mdns] [--mdns-name NAME] [--preset linux-release] [--engine-arg ARG ...]
#
# The gateway listens on every network interface by default; --local-only keeps the page to this computer. It listens
# on IPv4 alone unless --ipv6, or an IPv6 address in --host, asks for IPv6 as well.
#
# SCM_ENGINE_BIN and SCM_GATEWAY_BIN name other programs than the preset builds'; SCM_ENGINE_PROCESS names the process
# looked for as an engine that already runs (engine by default; the checks set it to their stand-in's name).

set -u

port=8765
host=0.0.0.0
ipv6=0
no_mdns=0
mdns_name=""
shared=0
browser=1
preset=linux-release
engine_args=""
nl='
'

usage() {
    cat <<'EOF'
usage: ./start.sh [--shared] [--port 8765] [--local-only | --host 0.0.0.0] [--ipv6] [--no-browser]
                  [--no-mdns] [--mdns-name NAME] [--preset linux-release] [--engine-arg ARG ...]

  --shared          the input and the output through PipeWire's shared device, so that other programs keep using
                    the sound card (by default the engine opens the card itself, exclusively)
  --port N          the page's port
  --local-only      the page on this computer only (--host 127.0.0.1); by default the gateway listens on every
                    network interface, so every device on those networks can open the page and control the
                    instrument, and it asks for no password
  --host H          the address the gateway listens on (0.0.0.0 by default); an IPv6 address listens on IPv6,
                    :: on every interface over IPv6 and IPv4
  --ipv6            IPv6 as well as IPv4 (the gateway listens on IPv4 alone without it): every interface, or with
                    --local-only also http://[::1]:N/
  --no-browser      does not open the page
  --no-mdns         no announcement on the network; by default the gateway announces itself by mDNS as
                    "soundcardlab on HOST", so that http://HOST.local:N/ opens the page
  --mdns-name NAME  the name it announces instead (at most 63 bytes, no dot or backslash)
  --preset P        the preset build to start (linux-release, linux-debug, linux-tsan, linux-clang-release)
  --engine-arg ARG  one more option for the engine (repeat it; the engine's --help lists them)

Ctrl+C, or closing the terminal, stops both programs.
EOF
}

say() { printf 'start.sh: %s\n' "$*" >&2; }

while [ $# -gt 0 ]; do
    case "$1" in
        --shared) shared=1 ;;
        --local-only) host=127.0.0.1 ;;
        --ipv6) ipv6=1 ;;
        --no-browser) browser=0 ;;
        --no-mdns) no_mdns=1 ;;
        --port|--host|--preset|--engine-arg|--mdns-name)
            if [ $# -lt 2 ]; then say "$1 needs a value."; usage >&2; exit 2; fi
            case "$1" in
                --port) port=$2 ;;
                --host) host=$2 ;;
                --preset) preset=$2 ;;
                --engine-arg) engine_args="$engine_args$2$nl" ;;
                --mdns-name) mdns_name=$2 ;;
            esac
            shift ;;
        -h|--help) usage; exit 0 ;;
        *) say "unknown option $1."; usage >&2; exit 2 ;;
    esac
    shift
done

root=$(cd "$(dirname "$0")" && pwd)
engine=${SCM_ENGINE_BIN:-$HOME/soundcard-engine-build/$preset/engine}
gateway=${SCM_GATEWAY_BIN:-$HOME/soundcard-gateway-build/$preset/gateway}

# ---- the programs and the tools this script uses ----------------------------------------------------------------
if [ ! -x "$gateway" ]; then
    say "the gateway is not built: $gateway does not exist or cannot run. Build it in $root/gateway with:"
    say "  cmake --preset $preset && cmake --build --preset $preset"
    exit 1
fi
if ! command -v setsid >/dev/null 2>&1; then
    say "setsid was not found. It keeps the terminal's Ctrl+C away from the two programs, so that this script stops"
    say "them in order; it is in the package util-linux on every mainstream distribution. Install it and run again."
    exit 1
fi

# The terminal's signals are taken before any program starts, so that none is left running by an early Ctrl+C.
stop=""
trap 'stop="Ctrl+C"' INT
trap 'stop="SIGTERM"' TERM
trap 'stop="the terminal closing"' HUP

# An engine of this user that already runs is used and left running (pgrep: package procps, or procps-ng).
running=""
if command -v pgrep >/dev/null 2>&1; then
    running=$(pgrep -u "$(id -u)" -x "${SCM_ENGINE_PROCESS:-engine}" | head -n 1)
else
    say "pgrep was not found (package procps, or procps-ng), so this script cannot tell whether an engine already"
    say "runs; it starts one. If another engine runs, stop it first: two engines on one sound card do not work."
fi

if [ -n "$running" ]; then
    say "an engine already runs (process $running); the gateway uses it, and it is left running at the end."
    epid=""
else
    if [ ! -x "$engine" ]; then
        say "the engine is not built: $engine does not exist or cannot run. Build it in $root/engine with:"
        say "  cmake --preset $preset && cmake --build --preset $preset"
        exit 1
    fi
    # fft_wisdom, in a build with FFTW: measures the FFT lengths not yet measured on this computer, once, into the
    # wisdom file the engine and the gateway read, and ends at once when all are there (notes/framework/
    # framework_plan.md, Section 98); with the engine's --fftw-wisdom FILE into that file, with off not at all.
    wisdom_tool=$(dirname "$engine")/fft_wisdom
    if [ -x "$wisdom_tool" ] && [ -z "$stop" ]; then
        wisdom_file=""
        prev=""
        old_ifs=$IFS
        IFS=$nl
        for a in $engine_args; do
            if [ "$prev" = "--fftw-wisdom" ]; then wisdom_file=$a; fi
            prev=$a
        done
        IFS=$old_ifs
        if [ -z "$wisdom_file" ]; then "$wisdom_tool"
        elif [ "$wisdom_file" != off ]; then "$wisdom_tool" --fftw-wisdom "$wisdom_file"
        fi
        if [ -n "$stop" ]; then
            say "stopped ($stop) while fft_wisdom measured; nothing was started."
            exit 0
        fi
    fi
    set --
    if [ "$shared" -eq 1 ]; then set -- --capture-shared --render-shared; fi
    if [ -n "$engine_args" ]; then
        old_ifs=$IFS
        IFS=$nl
        for a in $engine_args; do set -- "$@" "$a"; done
        IFS=$old_ifs
    fi
    setsid "$engine" "$@" &
    epid=$!
    sleep 1 &
    wait $! 2>/dev/null
    if [ -z "$stop" ] && ! kill -0 "$epid" 2>/dev/null; then
        wait "$epid"
        code=$?
        say "the engine ended at once (exit code $code); its messages above say why."
        exit "$code"
    fi
fi

gpid=""
if [ -z "$stop" ]; then
    gw_ipv6=""  # empty, or the one word --ipv6, so it is left unquoted below
    if [ "$ipv6" -eq 1 ]; then gw_ipv6=--ipv6; fi
    gw_mdns=""  # empty, or the one word --no-mdns; a name, which may hold spaces, goes quoted below
    if [ "$no_mdns" -eq 1 ]; then gw_mdns=--no-mdns; fi
    # --port-tries 1: this port or none, since the page is named on it without asking which program holds it (the
    # launcher instead looks for the port its gateway took; framework_plan.md, Section 148)
    setsid "$gateway" --host "$host" $gw_ipv6 $gw_mdns ${mdns_name:+--mdns-name} ${mdns_name:+"$mdns_name"} \
        --port "$port" --port-tries 1 --web "$root/frontend/web" &
    gpid=$!
fi

# ---- the page ---------------------------------------------------------------------------------------------------
# 127.0.0.1 for every interface, an IPv6 address in brackets, any other host as it is (gateway/src/listen_address.h)
case "$host" in
    ""|0.0.0.0|::|"[::]") url_host=127.0.0.1 ;;
    \[*\]) url_host=$host ;;
    *:*) url_host="[$host]" ;;
    *) url_host=$host ;;
esac
url="http://$url_host:$port/"
if [ -n "$stop" ]; then
    :
elif [ "$browser" -eq 1 ]; then
    sleep 1 &
    wait $! 2>/dev/null
    if [ -z "${DISPLAY:-}" ] && [ -z "${WAYLAND_DISPLAY:-}" ]; then
        say "no desktop session here (neither DISPLAY nor WAYLAND_DISPLAY is set): open $url in a browser."
    elif command -v xdg-open >/dev/null 2>&1; then
        setsid xdg-open "$url" >/dev/null 2>&1 &
    else
        say "xdg-open was not found (package xdg-utils), so the page is not opened: open $url in a browser."
    fi
else
    say "the page is at $url"
fi

# ---- wait until Ctrl+C, the terminal closing, or either program ending ----------------------------------------
ended=""
while [ -z "$stop" ]; do
    if [ -n "$epid" ] && ! kill -0 "$epid" 2>/dev/null; then ended=engine; break; fi
    if [ -n "$gpid" ] && ! kill -0 "$gpid" 2>/dev/null; then ended=gateway; break; fi
    sleep 1 &
    wait $! 2>/dev/null
done

if [ -n "$stop" ]; then
    if [ -n "$gpid" ]; then say "$stop: stopping the gateway${epid:+ and the engine}."
    else say "$stop: stopping the engine."; fi
else
    if [ "$ended" = engine ]; then wait "$epid"; else wait "$gpid"; fi
    code=$?
    say "the $ended ended (exit code $code): stopping the other${epid:+ program}."
fi

# Each program is sent SIGINT, as its own Ctrl+C; the engine after the gateway, so that the pages close first.
if [ -n "$gpid" ]; then kill -INT "$gpid" 2>/dev/null; fi
if [ -n "$epid" ]; then kill -INT "$epid" 2>/dev/null; fi
i=0
while [ $i -lt 20 ]; do
    alive=0
    if [ -n "$gpid" ] && kill -0 "$gpid" 2>/dev/null; then alive=1; fi
    if [ -n "$epid" ] && kill -0 "$epid" 2>/dev/null; then alive=1; fi
    if [ $alive -eq 0 ]; then break; fi
    sleep 1 &
    wait $! 2>/dev/null
    i=$((i + 2))
done
for p in $gpid $epid; do
    if kill -0 "$p" 2>/dev/null; then
        if [ "$p" = "$gpid" ]; then name=gateway; else name=engine; fi
        say "the $name did not stop within 10 s; it is ended."
        kill -KILL "$p" 2>/dev/null
    fi
done
wait 2>/dev/null
say "stopped."
exit 0

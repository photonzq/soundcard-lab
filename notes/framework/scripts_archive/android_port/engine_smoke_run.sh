#!/bin/sh
# Run on the Linux test computer: the engine's smoke run on a phone over adb (framework_plan.md, Section 159.12). Pushes
# the Android build's engine and engine_smoke_phone.sh into /data/local/tmp/scm on the phone and runs the script there.
# The phone's log is read by that script, on the phone and for the engine's process only; this side reads none of it.
#
#   sh engine_smoke_run.sh <adb serial> <engine build folder>
#
# The serial is the one `adb devices` lists (over Wi-Fi, the adb-<serial>._adb-tls-connect._tcp name).
set -u
[ $# -eq 2 ] || { echo "usage: engine_smoke_run.sh <adb serial> <engine build folder>" >&2; exit 2; }
serial=$1
build=$2
here=$(cd "$(dirname "$0")" && pwd)
export PATH="$HOME/Android/Sdk/platform-tools:$PATH"
a() { adb -s "$serial" "$@"; }
a shell mkdir -p /data/local/tmp/scm || exit 1
a push "$build/engine" /data/local/tmp/scm/engine | tail -n 1
a push "$here/engine_smoke_phone.sh" /data/local/tmp/scm/engine_smoke_phone.sh | tail -n 1
a shell chmod 755 /data/local/tmp/scm/engine
a shell sh /data/local/tmp/scm/engine_smoke_phone.sh
echo "==== done"

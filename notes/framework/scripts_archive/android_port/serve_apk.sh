#!/bin/sh
# Serves one APK, and nothing else, over HTTP, so that a phone on the same network can download and install it with
# its browser when adb cannot reach the phone. The APK is copied alone into an empty temporary folder, which Python's
# own HTTP server serves (its listing of "/" then names that one file); the folder is removed when the server stops.
# The phone needs the browser allowed to install apps (Android's "Install unknown apps"); an APK signed with the key of
# the installed app, and with a higher version code, installs over it and keeps its data (android/build_apk.sh).
#
# Usage: sh serve_apk.sh <APK> [port, default 8080] [address to listen on, default :: for every address, IPv4 and
#        IPv6; give the computer's own LAN address to keep it to that network]
# Stop it with Ctrl+C.
set -eu
[ $# -ge 1 ] || { echo "usage: sh serve_apk.sh <APK> [port] [address]" >&2; exit 2; }
apk=$1
port=${2:-8080}
bind=${3:-::}
[ -f "$apk" ] || { echo "serve_apk.sh: $apk is not a file" >&2; exit 2; }
command -v python3 >/dev/null 2>&1 || { echo "serve_apk.sh: python3 was not found: install it (Ubuntu and Debian: sudo apt install -y python3)" >&2; exit 2; }
dir=$(mktemp -d "${TMPDIR:-/tmp}/apk-serve.XXXXXX")
trap 'rm -rf "$dir"' EXIT
trap 'exit 130' INT TERM
cp "$apk" "$dir/"
name=$(basename "$apk")
echo "serving only $name on port $port (listening on $bind); stop with Ctrl+C"
echo "  open http://<this computer's address>:$port/$name on the phone"
python3 -m http.server "$port" --bind "$bind" --directory "$dir"

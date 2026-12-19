#!/bin/bash
# Rebuilds a tree's engine and gateway (the targets nuc_build.sh made, so only what changed compiles) and runs all the
# engine's diagnostic programs plus the gateway checks named, each reported as build.sh reports it: ok or FAIL with the
# program's last summary line, the full output kept in <build root>/checks/<name>.log.
# Usage: nuc_checks.sh <source tree> <build root> [gateway check ...]
set -uo pipefail
src=$1
out=$2
shift 2
cmake --build "$out/engine" --target engine diagnostics > "$out/engine-build.log" 2>&1 || { echo "engine build FAILED"; tail -30 "$out/engine-build.log"; exit 1; }
cmake --build "$out/gateway" --target gateway recorder gateway_checks > "$out/gateway-build.log" 2>&1 || { echo "gateway build FAILED"; tail -30 "$out/gateway-build.log"; exit 1; }
echo "warnings: $(grep -c 'warning:' "$out/engine-build.log") engine, $(grep -c 'warning:' "$out/gateway-build.log") gateway"
mkdir -p "$out/checks"
failed=""
run_check() {  # program, name
    "$1" > "$out/checks/$2.log" 2>&1
    code=$?
    summary=$(grep -E 'checks|passed|failed' "$out/checks/$2.log" | tail -n 1)
    if [ $code = 0 ]; then printf '   %-24s ok   %s\n' "$2" "$summary"; else printf '   %-24s FAIL %s\n' "$2" "$summary"; failed="$failed $2"; fi
}
for exe in "$out"/engine/*_checks; do  # every diagnostic program the diagnostics target builds
    [ -x "$exe" ] && run_check "$exe" "$(basename "$exe")"
done
export GATEWAY_SOURCE_DIR=$src/gateway
for n in "$@"; do
    run_check "$out/gateway/$n" "$n"
done
[ -n "$failed" ] && echo "FAILED:$failed" || echo "all passed"

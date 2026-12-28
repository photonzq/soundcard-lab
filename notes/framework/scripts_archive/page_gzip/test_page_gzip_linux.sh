#!/bin/sh
# Builds the gateway of a source tree with zlib-ng (GATEWAY_ZLIBNG, the static zlib-ng in ~/soundcard-deps/install/zlib-ng
# as the packages have it) in a build folder of its own, at low priority, and runs page_gzip_check and queue_check in
# the log folder (framework_plan.md, Section 43.3, item 2).
# Usage: test_page_gzip_linux.sh <source tree> <build folder> <log folder>
set -eu
SRC=$1
OUT=$2
LOGS=$3
mkdir -p "$LOGS"
nice -n 10 cmake -S "$SRC/gateway" -B "$OUT" -G Ninja -DCMAKE_BUILD_TYPE=Release -DGATEWAY_ZLIBNG=ON \
    "-Dzlib-ng_ROOT=$HOME/soundcard-deps/install/zlib-ng" > "$LOGS/configure.log" 2>&1
nice -n 10 cmake --build "$OUT" --target gateway page_gzip_check queue_check > "$LOGS/build.log" 2>&1
echo "warnings: $(grep -c 'warning' "$LOGS/build.log" || true)"
grep 'warning' "$LOGS/build.log" | head -5 || true
cd "$LOGS"
"$OUT/page_gzip_check" > page_gzip_check.log 2>&1 && echo "page_gzip_check passed" || echo "page_gzip_check FAILED"
head -1 page_gzip_check.log
tail -n 1 page_gzip_check.log
"$OUT/queue_check" > queue_check.log 2>&1 && echo "queue_check passed" || echo "queue_check FAILED"
tail -n 1 queue_check.log

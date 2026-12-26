#!/bin/sh
# A first build of an exported tree with clang on the Linux test computer: build.sh --fresh --run-checks with CC=clang
# and CXX=clang++ (CMake takes them at a build folder's first configure), HOME pointed at a scratch folder so that the
# preset build folders are this run's own, the libraries from the real ~/soundcard-deps/install, at low priority. The
# warnings build.sh counts, and each warning and error line, are kept for reading.
#
#   linux_clang_trial.sh <work folder>      the export is <work folder>/src; absolute paths only
#
# Writes <work folder>/logs/build.log, build.status (ok or failed) and warnings.txt (the compiler's warning and error
# lines, each once, with their counts).
set -u
W=$1
REAL_HOME=$HOME
mkdir -p "$W/home" "$W/logs"
cd "$W/src" || exit 1
if HOME="$W/home" CC=clang CXX=clang++ nice -n 15 ./build.sh --fresh --run-checks \
        --deps "${SOUNDCARD_DEPS:-$REAL_HOME/soundcard-deps/install}" > "$W/logs/build.log" 2>&1; then
    echo ok > "$W/logs/build.status"
else
    echo failed > "$W/logs/build.status"
fi
grep -E ': (warning|error)( C[0-9]+)?:' "$W/logs/build.log" | sed "s#$W/src/##" | sort | uniq -c | sort -rn \
    > "$W/logs/warnings.txt"

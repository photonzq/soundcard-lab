#!/bin/sh
# Builds the engine and the gateway of an exported tree with debug symbols for a heaptrack run on the Linux test
# computer: build.sh with its release preset (the package's optimisation) and -g added through CFLAGS and CXXFLAGS, which
# CMake takes into CMAKE_C_FLAGS and CMAKE_CXX_FLAGS at the first configure. The build runs with HOME set to a scratch
# folder, so that the preset build folders (~/soundcard-engine-build, ~/soundcard-gateway-build) are this run's own and
# the user's builds and packages stay untouched; the libraries come from the real ~/soundcard-deps/install.
#
#   linux_heaptrack_build.sh <work folder>      the export is <work folder>/src; absolute paths only
#
# Writes <work folder>/logs/build.log and build.status (ok or failed).
set -u
W=$1
REAL_HOME=$HOME
mkdir -p "$W/home" "$W/logs"
cd "$W/src" || exit 1
if HOME="$W/home" SOUNDCARD_DEPS="${SOUNDCARD_DEPS:-$REAL_HOME/soundcard-deps/install}" CFLAGS=-g CXXFLAGS=-g \
        nice -n 15 ./build.sh > "$W/logs/build.log" 2>&1; then
    echo ok > "$W/logs/build.status"
else
    echo failed > "$W/logs/build.status"
fi

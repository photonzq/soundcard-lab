#!/bin/sh
# Builds the Linux package (notes/framework/framework_plan.md, Section 38): the engine, the gateway, the recorder and
# the launcher with the static C++ runtime and static HDF5, then soundcardlab-<version>-linux-<processor>.tar.gz in the
# build folder $HOME/soundcard-package-build/linux. Run packaging/build_deps_linux.sh once before, for HDF5 and zlib.
# Needs a C++ compiler, CMake, Ninja, pkg-config and ALSA's headers (libasound2-dev or alsa-lib-devel). The package runs
# on distributions whose glibc is at least as new as the build machine's.
set -eu
cd "$(dirname "$0")/.."
cmake --preset package-linux
cmake --build --preset package-linux
cmake --build --preset package-linux --target package

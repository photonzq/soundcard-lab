#!/bin/sh
# Prints the source stamp of the Android build (notes/framework/framework_plan.md, Section 159.45): 16 hexadecimal
# digits of the SHA-256 over the SHA-256 of every file under engine/ and gateway/, in byte order of their paths. The
# stamp names the sources that build_android.sh compiled into the programs' libraries; it writes it beside them, and
# android/build_apk.sh compares it with its own tree's before it packs them, so that an APK never mixes the libraries
# of one tree with the pages, the Java classes and the bridge of another. It needs no git: the trees that are built
# are often exports without a repository.
#
#   sh packaging/android_source_stamp.sh <repository root>
set -eu
root=${1:?"android_source_stamp.sh: give the repository root"}
cd "$root"
[ -d engine ] && [ -d gateway ] || { echo "android_source_stamp.sh: $root holds no engine/ and gateway/" >&2; exit 1; }
find engine gateway -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -c1-16

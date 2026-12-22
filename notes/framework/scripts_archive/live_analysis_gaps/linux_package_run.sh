#!/bin/bash
# The runnable Linux package of one commit on the Linux test computer: packaging/build_package_linux.sh in an export
# of that commit (<work>/tree, exported with core.eol=lf), with a fresh ~/soundcard-package-build/linux (removed after,
# so that a later build from another copy of the sources configures afresh), then packaging/package_check_linux.py on
# the archive, and, when both pass, the package installed as ~/soundcardlab-release/soundcardlab-0.1.0-HASH-linux-x86_64
# (with its .tar.gz beside it) and ~/soundcardlab-release/current pointed to it; the older packages are kept.
# <work>/logs/status says where it stands. Arguments: <work> and the commit's short hash.
W=$1
H=$2
L=$W/logs
B=$HOME/soundcard-package-build/linux
R=$HOME/soundcardlab-release
N=soundcardlab-0.1.0-$H-linux-x86_64
mkdir -p "$L"
echo "package start $(date -Is)" >> "$L/status"
rm -rf "$B"
cd "$W/tree" || exit 1
nice -n 10 sh packaging/build_package_linux.sh > "$L/package-build.log" 2>&1
BUILT=$?
echo "package build exit $BUILT $(date -Is)" >> "$L/status"
A=$(ls "$B"/soundcardlab-*-linux-*.tar.gz 2>/dev/null | head -1)
if [ "$BUILT" -ne 0 ] || [ ! -f "$A" ]; then
    echo "no package: not installed" >> "$L/status"
    exit 1
fi
python3 packaging/package_check_linux.py "$A" > "$L/package-check.log" 2>&1
CHECKED=$?
echo "package check exit $CHECKED $(date -Is)" >> "$L/status"
if [ "$CHECKED" -ne 0 ]; then
    echo "package check failed: not installed, current left as it was" >> "$L/status"
    exit 1
fi
rm -rf "$R/$N.tmp" && mkdir -p "$R/$N.tmp"
tar -xzf "$A" -C "$R/$N.tmp"
TOP=$(ls "$R/$N.tmp")
rm -rf "$R/$N"
mv "$R/$N.tmp/$TOP" "$R/$N" && rmdir "$R/$N.tmp"
cp "$A" "$R/$N.tar.gz"
ln -sfn "$R/$N" "$R/current"
rm -rf "$B"
echo "installed $N, current -> it $(date -Is)" >> "$L/status"

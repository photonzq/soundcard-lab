#!/bin/bash
# The Linux package of the fft-library branch on the Linux test computer, in a work folder of its own: the export in
# <work>/tree, the build in <work>/build (the preset package-linux with another build folder), then
# packaging/package_check_linux.py on the archive. Nothing is installed and ~/soundcardlab-release is left alone.
# Arguments: <work>, the build number and the commit's short hash. <work>/logs/status says where it stands.
W=$1
export SCM_BUILD_NUMBER=$2
export SCM_COMMIT=$3
L=$W/logs
mkdir -p "$L"
echo "start $(date -Is)" >> "$L/status"
cd "$W/tree" || exit 1
rm -rf "$W/build"
{ nice -n 10 cmake --preset package-linux -B "$W/build" && nice -n 10 cmake --build "$W/build" &&
  nice -n 10 cmake --build "$W/build" --target package; } > "$L/package-build.log" 2>&1
BUILT=$?
echo "build exit $BUILT $(date -Is)" >> "$L/status"
A=$(ls "$W/build"/soundcardlab-*-linux-*.tar.gz 2>/dev/null | head -1)
if [ "$BUILT" -ne 0 ] || [ ! -f "$A" ]; then
    echo "no package" >> "$L/status"
    exit 1
fi
python3 packaging/package_check_linux.py "$A" > "$L/package-check.log" 2>&1
echo "check exit $? $(date -Is)" >> "$L/status"

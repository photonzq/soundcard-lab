#!/bin/bash
# Plan Section 141.5 on the Linux test computer: the package built from an export of main with this change's files laid
# over it (<work>/tree, line endings LF), with a fresh ~/soundcard-package-build/linux (removed after, so that a later
# build from another copy of the sources configures afresh), then packaging/package_check_linux.py on the archive,
# whose runs 7 to 9 check that the page is opened only in a desktop session. Nothing is installed: the runnable package
# is refreshed from the commit afterwards (live_analysis_gaps/linux_package_run.sh). <work>/logs/status says where it
# stands; the archive is kept in <work>. Argument: <work>.
W=$1
L=$W/logs
B=$HOME/soundcard-package-build/linux
mkdir -p "$L"
echo "start $(date -Is)" >> "$L/status"
rm -rf "$B"
cd "$W/tree" || exit 1
nice -n 10 sh packaging/build_package_linux.sh > "$L/package-build.log" 2>&1
echo "package build exit $? $(date -Is)" >> "$L/status"
A=$(ls "$B"/soundcardlab-*-linux-*.tar.gz 2>/dev/null | head -1)
if [ ! -f "$A" ]; then
    echo "no package" >> "$L/status"
    exit 1
fi
cp "$A" "$W/"
python3 packaging/package_check_linux.py "$A" > "$L/package-check.log" 2>&1
echo "package check exit $? $(date -Is)" >> "$L/status"
rm -rf "$B"

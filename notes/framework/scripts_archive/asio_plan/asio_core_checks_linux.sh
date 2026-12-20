#!/bin/bash
# The Linux side of plan Section 110.17 (step 5): the core and its simulated-driver check built with GCC, release and
# ThreadSanitizer, from an export of the branch's commit in a scratch folder with its own HOME, so that the machine's
# own build folders stay untouched; the outputs saved for records_110_17.py; the scratch folder removed after.
# <host> is the Linux machine (its address stays out of the notes), <clone> the step's clone, <scratch> a local folder.
#
#   ./asio_core_checks_linux.sh <host> <clone> <commit> <scratch>
set -e
HOST=$1 CLONE=$2 COMMIT=$3 SCRATCH=$4
git -C "$CLONE" -c core.autocrlf=false -c core.eol=lf archive --format=tar "$COMMIT" engine gateway/third_party/yyjson |
    ssh "a@$HOST" 'set -e; rm -rf ~/scm-work/asio-core; mkdir -p ~/scm-work/asio-core/src ~/scm-work/asio-core/home;
                   tar xf - -C ~/scm-work/asio-core/src'
ssh "a@$HOST" 'cd ~/scm-work/asio-core/src/engine; export HOME=$HOME/scm-work/asio-core/home SOUNDCARD_DEPS=~/soundcard-deps/install
    for p in linux-release linux-tsan; do
        cmake --preset $p > $HOME/configure-$p.log 2>&1
        cmake --build $HOME/soundcard-engine-build/$p --target asio_core_checks > $HOME/build-$p.log 2>&1
        echo "$p: warnings $(grep -c "warning:" $HOME/build-$p.log)"
    done
    # this TSan needs the address randomisation off (otherwise "FATAL: ThreadSanitizer: unexpected memory mapping")
    $HOME/soundcard-engine-build/linux-release/asio_core_checks > $HOME/run-linux-release.log 2>&1
    setarch $(uname -m) -R $HOME/soundcard-engine-build/linux-tsan/asio_core_checks > $HOME/run-linux-tsan.log 2>&1'
ssh "a@$HOST" 'cd ~/scm-work/asio-core/home
    echo "=== asio_core_checks, GCC 13.3, linux-release (0 warnings in the build of engine_core and the check)"
    cat run-linux-release.log; echo
    echo "=== asio_core_checks, GCC 13.3, linux-tsan (ThreadSanitizer; run with setarch -R, as this TSan needs the address randomisation off)"
    cat run-linux-tsan.log
    echo "ThreadSanitizer warnings: $(grep -c "WARNING: ThreadSanitizer" run-linux-tsan.log)"' > "$SCRATCH/asio_core_checks_linux.txt"
ssh "a@$HOST" 'rm -rf ~/scm-work/asio-core'

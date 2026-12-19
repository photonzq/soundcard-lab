#!/bin/bash
# Moves the Linux test computer's development folders from the USB stick (/mnt/artifacts) to its system SSD, as the
# user decided after the stick's writes (about 1 MB/s under btrfs) stalled builds for many minutes. The dependency
# installs and the two build folders, links into the stick until now, become real folders at the same paths in the home
# folder; every path recorded in them, CMake's caches included, runs through those links, so the trees stay valid and
# go on building incrementally. The package build folder, a stale cache, becomes an empty folder. The check runners and
# the logs are copied to ~/scm-work, where new work goes. The stick's copies are left as they are. Refuses while
# anything builds or runs. Run on that computer: bash move_dev_to_ssd.sh (or over ssh with bash -s).
set -euo pipefail
for p in engine gateway soundcardlab ninja cmake make; do
    if pgrep -x "$p" >/dev/null; then echo "not moving: $p is running"; exit 2; fi
done
if pgrep -f "build\.sh" >/dev/null; then echo "not moving: a build.sh is running"; exit 2; fi
cd "$HOME"
for name in soundcard-deps soundcard-engine-build soundcard-gateway-build; do
    if [ ! -L "$name" ]; then echo "$name is a folder already"; continue; fi
    target=$(readlink "$name")
    cp -a "$target" "$name.ssd-new"
    rm "$name"
    mv "$name.ssd-new" "$name"
    echo "$name: copied from $target"
done
if [ -L soundcard-package-build ]; then
    rm soundcard-package-build
    mkdir soundcard-package-build
    echo "soundcard-package-build: an empty folder (the stick's stale cache left behind)"
fi
mkdir -p "$HOME/scm-work"
for d in tools logs; do
    if [ ! -e "$HOME/scm-work/$d" ]; then
        cp -a "/mnt/artifacts/scm/$d" "$HOME/scm-work/$d"
        echo "scm-work/$d: copied"
    fi
done
du -sh "$HOME/soundcard-deps" "$HOME/soundcard-engine-build" "$HOME/soundcard-gateway-build" "$HOME/scm-work"

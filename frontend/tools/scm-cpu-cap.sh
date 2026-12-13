#!/bin/sh
# Cap every CPU's highest clock for performance measurements, until the next call or a reboot:
#   scm-cpu-cap MHZ   (400 to 4000)      scm-cpu-cap max   (back to full speed)
# Installed as /usr/local/sbin/scm-cpu-cap, owned by root, with a sudoers rule that lets the measuring user run only
# this program without a password (frontend/README.md, Profiling; perf_profile.py --clock runs it).
set -eu
case "${1:-}" in
  max) ;;
  ''|*[!0-9]*) echo "usage: scm-cpu-cap MHZ | max" >&2; exit 2 ;;
  *) [ "$1" -ge 400 ] && [ "$1" -le 4000 ] || { echo "MHZ must be 400 to 4000" >&2; exit 2; } ;;
esac
for c in /sys/devices/system/cpu/cpu[0-9]*/cpufreq; do
  if [ "$1" = max ]; then cat "$c/cpuinfo_max_freq" > "$c/scaling_max_freq"
  else echo $(( $1 * 1000 )) > "$c/scaling_max_freq"; fi
done
grep . /sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_max_freq

#!/bin/bash
# Opens the E2x2's streams up to N times (default 8) with the chop probe while tcpdump captures USB bus 3, until the
# digital loop (input 3) shows a slip in two openings. A capture is kept only for an opening with a slip; the others
# are deleted. Run from the folder that holds e2x2_chop_probe.py, e2x2_chop_analyse.py and pcap_slip.py.
#   ./usbmon_openings.sh <frontend folder> <engine program> [N] [seconds per opening]
set -u
FRONT=$1; ENGINE=$2; N=${3:-8}; SECS=${4:-33}
PY=${PYTHON:-python3}
found=0
for k in $(seq 1 "$N"); do
    if pgrep -x engine >/dev/null; then echo "an engine runs; stopping"; break; fi
    tcpdump -i usbmon3 -s 0 -B 8192 -w "usb_$k.pcap" 2> "usb_$k.tcpdump.txt" &
    tp=$!
    sleep 1
    timeout 120 "$PY" -u e2x2_chop_probe.py --frontend "$FRONT" --engine "$ENGINE" --out "usbrun_$k" --seconds "$SECS" \
        > "usbrun_$k.log" 2>&1
    sleep 0.5
    kill -INT "$tp"; wait "$tp" 2>/dev/null
    "$PY" e2x2_chop_analyse.py "usbrun_$k" > "usbrun_$k/analysis.txt" 2>&1
    runs=$(grep -E "^input 3: runs" "usbrun_$k/analysis.txt")
    echo "=== opening $k: $runs; $(grep -E 'dropped by kernel' "usb_$k.tcpdump.txt")"
    if echo "$runs" | grep -qE "runs of 8 or more exact zeros: [1-9]"; then
        "$PY" pcap_slip.py "usb_$k.pcap"
        found=$((found + 1))
        [ "$found" -ge 2 ] && break
    else
        rm -f "usb_$k.pcap" usbrun_$k/*.npy
    fi
    sleep 3
done
echo "openings with a slip: $found"

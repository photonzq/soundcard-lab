#!/bin/sh
# The frame-rate benchmark of performance_review.md ("Faster frame rates", "On the Linux computer") against an engine and
# a gateway on another computer: perf_matrix.py's 15 cases with the page in a headless Edge on this computer, the
# gateway started again with each case's rates by ssh, the other computer's processor use sampled by perf_sampler.py
# through ssh. The engine there must run already (for example in shared mode, started with nohup) and keep running.
#   sh perf_matrix_remote.sh USER@ADDRESS ADDRESS GATEWAY_PROGRAM REMOTE_PYTHON OUT_FOLDER [PYTHON]
# ADDRESS is the address the gateway listens on and the page opens (the cable's or the wireless network's); the
# gateway is stopped by its program's path only, so that no other gateway there is touched. Run from the repository's
# root on the computer that runs the browser.
set -u
host=$1; addr=$2; gw=$3; rpy=$4; out=$5; py=${6:-python}
restart="ssh -o BatchMode=yes $host 'pkill -INT -f ^$gw; sleep 2; cd /tmp; (nohup $gw --host $addr --port 8765 --fps {fps} --persist-rate {rate} > /tmp/perf-matrix-gw.log 2>&1 < /dev/null &); sleep 2'"
"$py" frontend/tools/perf_matrix.py --url "http://$addr:8765" --remote-cmd "ssh -o BatchMode=yes $host $rpy -" \
    --restart-cmd "$restart" --out "$out"
status=$?
ssh -o BatchMode=yes "$host" "pkill -INT -f ^$gw" || true
exit $status

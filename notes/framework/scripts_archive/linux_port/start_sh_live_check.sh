#!/bin/sh
# Live check of start.sh on Linux with the real engine and gateway (preset builds), in shared mode: started with the
# signals at their defaults as a terminal starts it, both programs and the page checked, then stopped by Ctrl+C (SIGINT
# to the script's process group) and, in a second run, by the terminal closing (SIGHUP to the group). Each run must end
# with the engine's "stopped", the gateway's own stop, nothing of either left running; what start.sh leaves in /dev/shm
# is listed. Run only when no other engine or gateway runs on the machine.
# Usage: sh start_sh_live_check.sh <repository root> <python 3 for the page request>   (needs cc)
set -u
ROOT=$1
PY=$2
T=$(mktemp -d /tmp/scm-startsh-live-XXXXXX)
fails=0
check() { if [ "$2" -eq 0 ]; then echo "  ok   $1"; else echo "  FAIL $1"; fails=$((fails + 1)); fi; }
printf '%s\n' '#include <signal.h>' '#include <unistd.h>' \
    'int main(int c, char **v) { (void)c; signal(SIGINT, SIG_DFL); signal(SIGTERM, SIG_DFL); signal(SIGHUP, SIG_DFL);' \
    '  execvp(v[1], v + 1); return 127; }' > "$T/sigdefault.c"
cc -O1 -o "$T/sigdefault" "$T/sigdefault.c" || { echo "FAIL the helper did not compile"; exit 1; }

if pgrep -u "$(id -u)" -x engine >/dev/null || pgrep -u "$(id -u)" -x gateway >/dev/null; then
    echo "FAIL another engine or gateway runs; not started"; exit 1
fi

run() {  # label, signal
    label=$1; sig=$2
    "$T/sigdefault" setsid "$ROOT/start.sh" --shared --no-browser > "$T/out" 2>&1 &
    s=$!
    sleep 6
    echo "== $label"
    check "the engine runs" "$(pgrep -u "$(id -u)" -x engine >/dev/null; echo $?)"
    check "the gateway runs" "$(pgrep -u "$(id -u)" -x gateway >/dev/null; echo $?)"
    page=$("$PY" -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8765/', timeout=5).status)" 2>&1)
    check "the page answers ($page)" "$([ "$page" = 200 ]; echo $?)"
    kill "-$sig" "-$s"
    i=0
    while kill -0 "$s" 2>/dev/null && [ $i -lt 30 ]; do sleep 1; i=$((i + 1)); done
    sed 's/^/     out: /' "$T/out" | grep -E 'start.sh|stopped|stop' | tail -8
    check "start.sh ended within 30 s ($i s)" "$([ $i -lt 30 ]; echo $?)"
    check "the engine stopped as on its own Ctrl+C (it printed stopped)" "$(grep -qx 'stopped' "$T/out" || grep -q '^stopped' "$T/out"; echo $?)"
    check "the gateway stopped (its stop logged)" "$(grep -qi 'gateway stopped' "$T/out"; echo $?)"
    check "start.sh said stopped" "$(grep -q 'start.sh: stopped' "$T/out"; echo $?)"
    check "nothing of either left running" "$(! pgrep -u "$(id -u)" -x engine >/dev/null && ! pgrep -u "$(id -u)" -x gateway >/dev/null; echo $?)"
    echo "     /dev/shm after: $(ls /dev/shm | grep scm | tr '\n' ' ')"
    sleep 2
}
run "Ctrl+C to the group" INT
run "the terminal closing (SIGHUP to the group)" HUP
rm -rf "$T"
if [ $fails -eq 0 ]; then echo "all checks passed"; else echo "$fails checks FAILED"; fi
[ $fails -eq 0 ]

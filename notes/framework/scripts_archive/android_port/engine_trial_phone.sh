#!/system/bin/sh
# One trial run of the engine on the phone, from adb's shell (framework_plan.md, Section 159.14): in /data/local/tmp/scm,
# the engine started with the options given, its state read after the seconds given, stopped with SIGINT as Ctrl+C
# would, and then its exit status, everything it printed, and the phone's log for that process only, read on the phone
# (Section 159.12): the lines of its process since its start, and the crash buffer's line that would name it.
#
#   sh engine_trial_phone.sh <name> <seconds> [engine options...]
#
# The engine's output goes to <name>.log beside it.
cd /data/local/tmp/scm || exit 1
name=$1; secs=$2; shift 2
t0=$(date +%s)
./engine "$@" > "$name.log" 2>&1 &
p=$!
sleep "$secs"
if [ -d "/proc/$p" ]; then
    echo "---- the engine after $secs s (pid $p)"
    grep -E "^(State|Threads|VmRSS|RssAnon)" "/proc/$p/status"
    kill -INT "$p"
    t=0
    while [ -d "/proc/$p" ] && [ "$t" -lt 50 ]; do sleep 0.1; t=$((t + 1)); done
    echo "ended about $((t * 100)) ms after SIGINT"
else
    echo "---- the engine had already ended before $secs s"
fi
wait "$p"
echo "exit status $?"
echo "---- what the engine printed ($name.log)"
cat "$name.log"
echo "---- the phone's log, this process only (pid $p, since $t0 s)"
logcat -d -T "$t0.000" --pid="$p"
logcat -d -b crash -T "$t0.000" -e "pid: $p, tid: "
echo "---- end"

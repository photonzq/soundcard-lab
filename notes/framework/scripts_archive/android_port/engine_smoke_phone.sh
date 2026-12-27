#!/system/bin/sh
# The engine's smoke run on a phone, from adb's shell (framework_plan.md, Section 159.12): in /data/local/tmp/scm, beside
# the engine that engine_smoke_run.sh pushed there, three runs with the engine's defaults, which ask the stand-in backend
# for the default endpoints and so leave the engine without streams, its smallest configuration (the engine refuses
# --no-capture with --no-render). Stopped by SIGINT after 4 s, by SIGTERM after 4 s, and by SIGINT after 20 s. While
# each runs, the process's state, threads and memory are read from /proc, and the shared regions it maps are listed;
# then the signal is sent, the time to the end is measured in steps of 0.1 s (at most 5 s), and the exit status and the
# engine's output are printed.
#
# The phone's log is read here, on the phone, and only for the engine's process (the user's wish: nothing beyond what the
# check needs): logcat's --pid with -T keeps the lines of that process since its start, which is where an SELinux
# denial of it or a fatal message of its C library appears, and -e on the crash buffer keeps the one line in which
# Android's crash handler names it. So no other process's line leaves the phone. The engine itself writes nothing to
# the log (its output goes to <name>.log), so on a run without trouble both reads print nothing.
cd /data/local/tmp/scm || exit 1

run() {  # name, signal, seconds, engine options...
    name=$1; sig=$2; secs=$3; shift 3
    echo "==== $name: ./engine $*; SIG$sig after $secs s"
    t0=$(date +%s)
    ./engine "$@" > "$name.log" 2>&1 &
    p=$!
    sleep "$secs"
    if [ -d "/proc/$p" ]; then
        grep -E "^(State|Threads|VmRSS|VmHWM|RssAnon|RssFile|RssShmem)" "/proc/$p/status"
        echo "shared regions mapped (lines of /proc/$p/maps): $(grep -cE 'ashmem|memfd' "/proc/$p/maps")"
        grep -E 'ashmem|memfd' "/proc/$p/maps" | awk '{print $6, $7}' | sort | uniq -c
        kill "-$sig" "$p"
        t=0
        while [ -d "/proc/$p" ] && [ "$t" -lt 50 ]; do sleep 0.1; t=$((t + 1)); done
        echo "ended about $((t * 100)) ms after the signal"
    else
        echo "the engine had already ended before $secs s"
    fi
    wait "$p"
    echo "exit status $?"
    echo "---- its output"
    cat "$name.log"
    echo "---- the phone's log, this process only (pid $p, since $t0 s)"
    logcat -d -T "$t0.000" --pid="$p"
    logcat -d -b crash -T "$t0.000" -e "pid: $p, tid: "
    echo "---- end of the log lines"
}

run defaults_int INT 4
run defaults_term TERM 4
run defaults_long INT 20

#!/bin/sh
# Check of start.sh's stopping (Linux), with stand-in programs instead of the engine and the gateway, so that it plays
# nothing, opens no port and can run beside other work. The stand-ins are a small C program that, like the engine,
# takes SIGINT and SIGTERM through sigaction (a program a shell starts in the background begins with SIGINT ignored
# and must install its own handler) and logs what reached it; they run under names of their own (scm-sti-*), so that
# an engine another session runs is neither found nor touched. Cases: Ctrl+C sent to the script's process group (as a
# terminal sends it), the terminal closing (SIGHUP to the group), the gateway ending by itself, an engine that will not
# stop, a gateway that is not built, and an engine that already runs. Each prints ok or FAIL.
# Usage: sh start_sh_check.sh <path of start.sh>   (needs a C compiler, cc)
set -u
START=$1
T=$(mktemp -d /tmp/scm-startsh-XXXXXX)
mkdir -p "$T/frontend/web" "$T/bin"
cp "$START" "$T/start.sh"
chmod +x "$T/start.sh"
fails=0

cat > "$T/standin.c" <<'CEOF'
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
static const char *name, *mode, *logpath;
static volatile sig_atomic_t got = 0;
static void note(const char *text) {
    FILE *f = fopen(logpath, "a");
    if (f) { fprintf(f, "%s: %s\n", name, text); fclose(f); }
}
static void on(int sig) { got = sig; }
int main(int argc, char **argv) {
    name = argv[1];
    logpath = getenv("STANDIN_LOG");
    const char *key = strcmp(name, "engine") == 0 ? "STANDIN_ENGINE" : "STANDIN_GATEWAY";
    mode = getenv(key) ? getenv(key) : "";
    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_handler = on;
    sigemptyset(&sa.sa_mask);
    sigaction(SIGINT, &sa, NULL);
    sigaction(SIGTERM, &sa, NULL);
    char line[512];
    int n = snprintf(line, sizeof line, "started, session %d, args", (int)getsid(0));
    for (int i = 2; i < argc && n < (int)sizeof line - 2; ++i) n += snprintf(line + n, sizeof line - n, " %s", argv[i]);
    note(line);
    time_t end = time(NULL) + (strcmp(mode, "end") == 0 ? 2 : 120);
    while (time(NULL) < end) {
        usleep(100000);
        if (got) {
            note(got == SIGINT ? "got SIGINT" : "got SIGTERM");
            got = 0;
            if (strcmp(mode, "stubborn") == 0) continue;
            usleep(300000);
            note("stopped");
            return 0;
        }
    }
    note("ended by itself");
    return 3;
}
CEOF
if ! cc -O1 -o "$T/bin/scm-sti" "$T/standin.c"; then echo "FAIL the stand-in did not compile"; exit 1; fi
# A shell can trap no signal that was ignored when it started, and a program started in the background of a shell (as
# this check starts start.sh) begins with SIGINT ignored; a terminal starts start.sh in the foreground with the signals
# at their defaults. This helper puts SIGINT, SIGTERM and SIGHUP back to their defaults and then runs its arguments.
printf '%s\n' '#include <signal.h>' '#include <unistd.h>' \
    'int main(int c, char **v) { (void)c; signal(SIGINT, SIG_DFL); signal(SIGTERM, SIG_DFL); signal(SIGHUP, SIG_DFL);' \
    '  execvp(v[1], v + 1); return 127; }' > "$T/sigdefault.c"
if ! cc -O1 -o "$T/bin/sigdefault" "$T/sigdefault.c"; then echo "FAIL the helper did not compile"; exit 1; fi
for n in engine gateway; do
    cp "$T/bin/scm-sti" "$T/bin/scm-sti-$n"
    printf '#!/bin/sh\nexec "%s/bin/scm-sti-%s" %s "$@"\n' "$T" "$n" "$n" > "$T/bin/$n"
    chmod +x "$T/bin/$n"
done
export SCM_ENGINE_BIN="$T/bin/engine" SCM_GATEWAY_BIN="$T/bin/gateway" SCM_ENGINE_PROCESS=scm-sti-engine

check() {  # name, result of the test (0 = true)
    if [ "$2" -eq 0 ]; then echo "  ok   $1"; else echo "  FAIL $1"; fails=$((fails + 1)); fi
}

run_case() {  # label, signal sent to the script's process group after 3 s (or none); STANDIN_* set by the caller
    label=$1
    sig=$2
    : > "$T/log"
    export STANDIN_LOG="$T/log"
    "$T/bin/sigdefault" setsid "$T/start.sh" --no-browser --shared > "$T/out" 2>&1 &
    s=$!
    sleep 3
    # dash's kill takes no "--": the negative number after the signal names the process group.
    if [ "$sig" != none ]; then kill "-$sig" "-$s"; fi
    i=0
    while kill -0 "$s" 2>/dev/null && [ $i -lt 30 ]; do sleep 1; i=$((i + 1)); done
    echo "== $label"
    sed 's/^/     log: /' "$T/log"
    sed 's/^/     out: /' "$T/out"
}

alive() { pgrep -f "$T/bin/scm-sti-" >/dev/null 2>&1; }
# After each case's checks: anything left is ended, so that one failure does not spill into the next case.
clean() { pkill -KILL -f "$T/start.sh" 2>/dev/null; pkill -KILL -f "$T/bin/scm-sti-" 2>/dev/null; sleep 1; }

# 1. Ctrl+C: SIGINT to the script's process group, as a terminal sends it.
run_case "Ctrl+C to the group" INT
check "both programs got SIGINT once" "$([ "$(grep -c 'got SIGINT' "$T/log")" -eq 2 ]; echo $?)"
check "both stopped as on their own Ctrl+C" "$([ "$(grep -c ': stopped' "$T/log")" -eq 2 ]; echo $?)"
check "the engine was started in shared mode" "$(grep -q 'engine: started.*--capture-shared --render-shared' "$T/log"; echo $?)"
check "the programs ran in a session of their own" "$(! grep -q "session $s," "$T/log"; echo $?)"
check "the script said Ctrl+C and stopped" "$(grep -q 'Ctrl+C: stopping the gateway and the engine' "$T/out" && grep -q 'start.sh: stopped' "$T/out"; echo $?)"
check "nothing left running" "$(! alive; echo $?)"

clean

# 2. The terminal closing: SIGHUP to the group reaches the script alone; the programs get SIGINT from it.
run_case "SIGHUP to the group" HUP
check "both got SIGINT, none SIGHUP" "$([ "$(grep -c 'got SIGINT' "$T/log")" -eq 2 ] && ! grep -q SIGHUP "$T/log"; echo $?)"
check "the script named the terminal closing" "$(grep -q 'the terminal closing: stopping' "$T/out"; echo $?)"
check "nothing left running" "$(! alive; echo $?)"

clean

# 3. The gateway ends by itself: the engine is stopped.
STANDIN_GATEWAY=end run_case "the gateway ends by itself" none
check "the script saw the gateway end" "$(grep -q 'the gateway ended (exit code 3): stopping the other program' "$T/out"; echo $?)"
check "the engine got SIGINT and stopped" "$(grep -q 'engine: got SIGINT' "$T/log" && grep -q 'engine: stopped' "$T/log"; echo $?)"
check "nothing left running" "$(! alive; echo $?)"

clean

# 4. An engine that ignores SIGINT: ended outright after 10 s, with a message.
STANDIN_ENGINE=stubborn run_case "an engine that will not stop" INT
check "the engine was ended after 10 s, and said so" "$(grep -q 'the engine did not stop within 10 s; it is ended' "$T/out"; echo $?)"
check "nothing left running" "$(! alive; echo $?)"

clean

# 5. A gateway that is not built: a message naming it and how to build it, and nothing started.
: > "$T/log"
SCM_GATEWAY_BIN="$T/bin/none" "$T/start.sh" --no-browser > "$T/out" 2>&1
code=$?
echo "== the gateway not built"
sed 's/^/     out: /' "$T/out"
check "exit code 1 and the gateway named" "$([ $code -eq 1 ] && grep -q 'the gateway is not built' "$T/out" && grep -q 'cmake --preset linux-release' "$T/out"; echo $?)"
check "nothing started" "$([ ! -s "$T/log" ]; echo $?)"

# 6. An engine that already runs (a process of the engine's name, here the stand-in's): used and left running.
: > "$T/log"
export STANDIN_LOG="$T/log"
"$T/bin/engine" &
pre=$!
sleep 1
run_case "an engine already runs" INT
check "the script used it" "$(grep -q 'an engine already runs' "$T/out"; echo $?)"
check "the running engine got no signal and still runs" "$(! grep -q 'engine: got' "$T/log" && kill -0 $pre 2>/dev/null; echo $?)"
check "the gateway was stopped" "$(grep -q 'gateway: stopped' "$T/log"; echo $?)"
kill -INT $pre 2>/dev/null
wait $pre 2>/dev/null

clean
rm -rf "$T"
if [ $fails -eq 0 ]; then echo "all checks passed"; else echo "$fails checks FAILED"; fi
[ $fails -eq 0 ]

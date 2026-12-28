"""Plan Section 159.55, claim 2: a stop asked before a program has started is not lost. ProgramService's worker starts
no program once a stop was asked, and stopProgram calls the stop function again every 100 ms until the program has
returned, for at most 30 s, since the gateway clears its quit flag when it starts (gw_init) and Bridge.stop finds no
function before the library is loaded. EngineService's Stop, in a process where no engine runs, ends a gateway that
its state shows running alone. Every anchor must occur once, else nothing is written; line endings kept. Run from the
repository's root."""
import sys
from pathlib import Path

EDITS = {
    "android/src/scm/app/ProgramService.java": [
        ("""    private static final long STACK_BYTES = 8L * 1024 * 1024;
""",
         """    private static final long STACK_BYTES = 8L * 1024 * 1024;
    /**
     * A stop asked is called again at this interval until the program has returned, for at most STOP_RETRY_MS (Section
     * 159.55, claim 2): before the program's library is loaded Bridge.stop finds no stop function, and the gateway
     * clears its quit flag when it starts (gw_init in gateway/src/gw_core.cpp), so one call made during the start would
     * be lost. Calling a stop function again does nothing more than the first call did.
     */
    private static final long STOP_RETRY_INTERVAL_MS = 100;
    private static final long STOP_RETRY_MS = 30000;
"""),
        ("""    private static boolean stopAsked;
    private static ProgramService live;
""",
         """    private static boolean stopAsked;
    private static boolean stopRetrying;
    private static ProgramService live;
"""),
        ("""                public void run() {
                    final int status = Bridge.run("lib" + name + ".so", "scm_" + name + "_main", argv, log.getPath(),
                                                  environment);""",
         """                public void run() {
                    final boolean asked;
                    synchronized (RUN) {
                        asked = stopAsked;
                    }
                    // a stop asked before the program starts: the program is not started at all
                    final int status = asked ? 0
                                             : Bridge.run("lib" + name + ".so", "scm_" + name + "_main", argv,
                                                          log.getPath(), environment);"""),
        ("""    /**
     * Asks the program to stop as Ctrl+C does; it returns on its own thread shortly after. False if the stop function
     * was not found in this process.
     */
    final boolean stopProgram() {
        synchronized (RUN) {
            stopAsked = true;
        }
        return Bridge.stop("lib" + program() + ".so", "scm_" + program() + "_stop");
    }""",
         """    /**
     * Asks the program to stop as Ctrl+C does; it returns on its own thread shortly after. False if the stop function
     * was not found in this process at the first call; while the program has not returned, the call is made again
     * every STOP_RETRY_INTERVAL_MS, so that a stop asked while the program starts still reaches it.
     */
    final boolean stopProgram() {
        final String library = "lib" + program() + ".so";
        final String entry = "scm_" + program() + "_stop";
        final boolean retry;
        synchronized (RUN) {
            stopAsked = true;
            retry = worker != null && !ended && !stopRetrying;
            if (retry) stopRetrying = true;
        }
        final boolean found = Bridge.stop(library, entry);
        if (retry) {
            new Thread(new Runnable() {
                @Override
                public void run() {
                    final long until = SystemClock.uptimeMillis() + STOP_RETRY_MS;
                    while (SystemClock.uptimeMillis() < until) {
                        SystemClock.sleep(STOP_RETRY_INTERVAL_MS);
                        synchronized (RUN) {
                            if (ended) return;
                        }
                        Bridge.stop(library, entry);
                    }
                }
            }, program() + "-stop").start();
        }
        return found;
    }"""),
        ("""import android.app.Service;
import android.os.Process;
""",
         """import android.app.Service;
import android.os.Process;
import android.os.SystemClock;
"""),
    ],
    "android/src/scm/app/GatewayService.java": [
        ("""        say(stopProgram() ? "app: the engine's service let the gateway go; the gateway's stop is called"
                          : "app: the engine's service let the gateway go; the gateway's stop function was not found");""",
         """        say(stopProgram() ? "app: the engine's service let the gateway go; the gateway's stop is called"
                          : "app: the engine's service let the gateway go before the gateway had started; its stop is "
                            + "called again until it returns");"""),
    ],
    "android/src/scm/app/EngineService.java": [
        ("""        if (!programStarted()) {  // a Stop after the engine's process had ended: nothing runs here
            stopSelf();
            return;
        }""",
         """        if (!programStarted()) {  // a Stop after the engine's process had ended: nothing runs here
            endLoneGateway();
            stopSelf();
            return;
        }"""),
        ("""    /**
     * Waits until the gateway's state says it has ended, or its process is gone, for at most GATEWAY_WAIT_MS; whether
     * it ended in that time.
     */""",
         """    /**
     * A Stop in a process where no engine runs, while the gateway's state says it runs in a process that is there: that
     * gateway outlived its engine, whose service no longer binds it, and nothing else would stop it, so its process is
     * ended (Section 159.55, claim 2). Android lets an app end only processes of its own user id.
     */
    private void endLoneGateway() {
        final String[] words = AppFiles.read(new AppFiles(this).state("gateway")).trim().split("\\\\s+");
        if (words.length < 2 || !words[0].equals("running") || !new File("/proc/" + words[1]).exists()) return;
        try {
            final int pid = Integer.parseInt(words[1]);
            if (pid == android.os.Process.myPid()) return;
            say("app: Stop: no engine runs, but the gateway still did (process " + pid + "); the app ends it");
            android.os.Process.killProcess(pid);
        } catch (NumberFormatException e) {
            // not a process number: nothing to end
        }
    }

    /**
     * Waits until the gateway's state says it has ended, or its process is gone, for at most GATEWAY_WAIT_MS; whether
     * it ended in that time.
     */"""),
    ],
}

out = {}
for path, edits in EDITS.items():
    data = Path(path).read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in data else "\n"
    for old, new in edits:
        o, n = old.replace("\n", nl), new.replace("\n", nl)
        if data.count(o) != 1:
            sys.exit(f"{path}: anchor found {data.count(o)} times, nothing written: {old[:60]!r}")
        data = data.replace(o, n)
    out[path] = data
for path, data in out.items():
    Path(path).write_bytes(data.encode("utf-8"))
    print("written", path)

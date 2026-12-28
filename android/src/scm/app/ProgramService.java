package scm.app;

import android.app.Service;
import android.os.Process;
import android.os.SystemClock;

import java.io.File;

/**
 * A program run in its service's own process (framework_plan.md, Sections 159.10, 159.23, 159.27 and 159.29): the
 * entry function of its library on a thread of its own, its standard output and error in its log, and its state in a
 * file that the activity reads. Each run has a process of its own, which the service ends once the program has
 * returned, so that the next run meets the program's statics afresh. A run's log starts empty, and the log of the run
 * before is kept beside it as <program>.previous.log, so that the lines of a Stop outlive the next Start.
 *
 * The run is kept per process, not per service object: Android may destroy a service's object and make a new one in
 * the same process while the program goes on, and a Stop that reaches the new object must still find the program.
 * When the program returns, the service object that Android keeps at that moment is told.
 */
abstract class ProgramService extends Service {
    /**
     * The program's thread's stack: 8 MiB, the stack the programs' main thread has where they run today (ulimit -s gives
     * 8192 KiB on the Linux test computer). A Java thread's default stack is much smaller.
     */
    private static final long STACK_BYTES = 8L * 1024 * 1024;
    /**
     * A stop asked is called again at this interval until the program has returned, for at most STOP_RETRY_MS (Section
     * 159.55, claim 2): before the program's library is loaded Bridge.stop finds no stop function, and the gateway
     * clears its quit flag when it starts (gw_init in gateway/src/gw_core.cpp), so one call made during the start would
     * be lost. Calling a stop function again does nothing more than the first call did.
     */
    private static final long STOP_RETRY_INTERVAL_MS = 100;
    private static final long STOP_RETRY_MS = 30000;

    /**
     * The program's run in this process: its thread once started, whether it has returned, whether its stop has been
     * asked, and the live service object.
     */
    private static final Object RUN = new Object();
    private static Thread worker;
    private static boolean ended;
    private static boolean stopAsked;
    private static boolean stopRetrying;
    private static ProgramService live;

    /** "engine" or "gateway": the library lib<name>.so, its functions scm_<name>_main and scm_<name>_stop, its files. */
    abstract String program();

    /** Called on the program's thread once its entry function has returned, on the service object Android keeps. */
    abstract void onProgramEnded(int status);

    /** NAME=value pairs the program needs beyond HOME and TMPDIR; none by default. */
    String[] extraEnvironment() {
        return new String[0];
    }

    @Override
    public void onCreate() {
        super.onCreate();
        synchronized (RUN) {
            live = this;
        }
    }

    @Override
    public void onDestroy() {
        final boolean unasked;
        synchronized (RUN) {
            if (live == this) live = null;
            unasked = worker != null && !ended && !stopAsked;
        }
        // Once a stop has been asked, the object may go while the program returns: Android destroys a bound service's
        // object as soon as its last client unbinds, which is how the gateway ends at every Stop (Section 159.27). Only
        // a destruction with no stop asked is told.
        if (unasked) say("app: Android has destroyed the " + program() + "'s service object (" + id() + ") while the "
                         + program() + " runs, with no stop asked; it goes on in this process");
        super.onDestroy();
    }

    /**
     * This service object, as the app's lines name it: its identity hash, which tells objects apart within one process
     * only (two processes may give the same), and its process.
     */
    final String id() {
        return Integer.toHexString(System.identityHashCode(this)) + " in process " + Process.myPid();
    }

    /** Starts the program with these arguments unless this process has started it already; false if it had. */
    final boolean startProgram(String[] args) {
        synchronized (RUN) {
            if (worker != null) return false;
            final AppFiles files = new AppFiles(this);
            files.home.mkdirs();
            files.logs.mkdirs();
            final File log = files.log(program());
            // The last run's log is kept as <program>.previous.log, the one before it dropped; if the rename fails, the
            // log is emptied all the same.
            final File previous = new File(files.logs, program() + ".previous.log");
            if (log.exists()) {
                previous.delete();
                log.renameTo(previous);
            }
            AppFiles.write(log, "", false);  // each run's console starts empty
            AppFiles.write(files.state(program()), "running " + Process.myPid(), false);
            final String[] argv = new String[args.length + 1];
            argv[0] = program();
            System.arraycopy(args, 0, argv, 1, args.length);
            final String[] common = files.environment();
            final String[] extra = extraEnvironment();
            final String[] environment = new String[common.length + extra.length];
            System.arraycopy(common, 0, environment, 0, common.length);
            System.arraycopy(extra, 0, environment, common.length, extra.length);
            final String name = program();
            worker = new Thread(null, new Runnable() {
                @Override
                public void run() {
                    final boolean asked;
                    synchronized (RUN) {
                        asked = stopAsked;
                    }
                    // a stop asked before the program starts: the program is not started at all
                    final int status = asked ? 0
                                             : Bridge.run("lib" + name + ".so", "scm_" + name + "_main", argv,
                                                          log.getPath(), environment);
                    AppFiles.write(files.state(name), "ended " + status, false);
                    final ProgramService s;
                    synchronized (RUN) {
                        ended = true;
                        s = live;
                    }
                    if (s != null) s.onProgramEnded(status);
                    else Process.killProcess(Process.myPid());  // no service object left to end the process
                }
            }, name, STACK_BYTES);
            worker.start();
            return true;
        }
    }

    final boolean programStarted() {
        synchronized (RUN) {
            return worker != null;
        }
    }

    final boolean programEnded() {
        synchronized (RUN) {
            return ended;
        }
    }

    /**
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
    }

    /** Appends a line of the app's own to the program's console. */
    final void say(String line) {
        AppFiles files = new AppFiles(this);
        files.logs.mkdirs();
        AppFiles.write(files.log(program()), line + "\n", true);
    }

    /** Ends this service's process, once the program has returned and nothing needs the service any more. */
    final void endProcess() {
        Process.killProcess(Process.myPid());
    }
}

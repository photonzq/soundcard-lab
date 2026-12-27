package scm.app;

import android.app.Service;
import android.os.Process;

import java.io.File;

/**
 * A program run in its service's own process (framework_plan.md, Sections 159.10 and 159.23): the entry function of
 * its library on a thread of its own, its standard output and error in its log, and its state in a file that the
 * activity reads. Each run has a process of its own, which the service ends once the program has returned, so that
 * the next run meets the program's statics afresh.
 */
abstract class ProgramService extends Service {
    /**
     * The program's thread's stack: 8 MiB, the stack the programs' main thread has where they run today (ulimit -s gives
     * 8192 KiB on the Linux test computer). A Java thread's default stack is much smaller.
     */
    private static final long STACK_BYTES = 8L * 1024 * 1024;

    private Thread worker;
    private boolean ended;

    /** "engine" or "gateway": the library lib<name>.so, its functions scm_<name>_main and scm_<name>_stop, its files. */
    abstract String program();

    /** Called on the program's thread once its entry function has returned. */
    abstract void onProgramEnded(int status);

    /** NAME=value pairs the program needs beyond HOME and TMPDIR; none by default. */
    String[] extraEnvironment() {
        return new String[0];
    }

    /** Starts the program with these arguments unless this process has started it already; false if it had. */
    final synchronized boolean startProgram(String[] args) {
        if (worker != null) return false;
        final AppFiles files = new AppFiles(this);
        files.home.mkdirs();
        files.logs.mkdirs();
        final File log = files.log(program());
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
        worker = new Thread(null, new Runnable() {
            @Override
            public void run() {
                final int status = Bridge.run("lib" + program() + ".so", "scm_" + program() + "_main", argv,
                                              log.getPath(), environment);
                AppFiles.write(files.state(program()), "ended " + status, false);
                synchronized (ProgramService.this) {
                    ended = true;
                }
                onProgramEnded(status);
            }
        }, program(), STACK_BYTES);
        worker.start();
        return true;
    }

    final synchronized boolean programStarted() {
        return worker != null;
    }

    final synchronized boolean programEnded() {
        return ended;
    }

    /** Asks the program to stop as Ctrl+C does; it returns on its own thread shortly after. */
    final void stopProgram() {
        Bridge.stop("lib" + program() + ".so", "scm_" + program() + "_stop");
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

package scm.app;

import android.app.Service;
import android.content.Intent;
import android.os.Binder;
import android.os.IBinder;
import android.os.Process;

import java.io.File;

/**
 * The recorder's service, in the app's process ":recorder" (framework_plan.md, Sections 159.10 and 159.24). The
 * engine's service binds it when the engine starts, so that it waits, idle, for a recording: its thread listens on an
 * abstract socket until the gateway sends a recorder's arguments with the recording's log, and then runs the recorder,
 * which records from the engine and stops on the gateway's SIGTERM as from a shell. Once the recorder has returned, the
 * service ends its process, so that the next recording meets the recorder's statics afresh; the engine's service then
 * binds a new one. The app records one recording at a time.
 */
public final class RecorderService extends Service {
    /** The socket's name, which the gateway's service passes to the gateway in SCM_APP_RECORDER. */
    static final String SOCKET = "soundcardlab-recorder";
    /** The thread's stack, as the other programs' (ProgramService). */
    private static final long STACK_BYTES = 8L * 1024 * 1024;

    private Thread worker;
    private boolean taken;

    @Override
    public synchronized IBinder onBind(Intent intent) {
        if (worker == null) {
            worker = new Thread(null, new Runnable() {
                @Override
                public void run() {
                    serve();
                }
            }, "recorder", STACK_BYTES);
            worker.start();
        }
        return new Binder();
    }

    private void serve() {
        final AppFiles files = new AppFiles(this);
        files.logs.mkdirs();
        final File state = files.state("recorder");
        AppFiles.write(state, "idle " + Process.myPid(), false);
        final String[] args = Bridge.waitRecorder(SOCKET);
        if (args == null) {
            AppFiles.write(state, "failed: the socket " + SOCKET + " could not be opened", false);
            return;  // the engine's service ends this process when it unbinds it
        }
        synchronized (this) {
            taken = true;
        }
        AppFiles.write(state, "running " + Process.myPid(), false);
        final int status = Bridge.runRecorder("librecorder.so", "scm_recorder_main", args, files.environment());
        AppFiles.write(state, "ended " + status, false);
        Process.killProcess(Process.myPid());
    }

    @Override
    public boolean onUnbind(Intent intent) {
        // An idle service, unbound at Stop, ends its process; a recorder that runs finishes its recording first, which
        // the engine's service waits for before it unbinds.
        final boolean idle;
        synchronized (this) {
            idle = !taken;
        }
        if (idle) Process.killProcess(Process.myPid());
        return false;
    }
}

package scm.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.SystemClock;

import java.io.File;

/**
 * The engine's foreground service, in the app's process ":engine" (framework_plan.md, Sections 159.7, 159.10, 159.23,
 * 159.24 and 159.31). Start runs the engine, binds the gateway's service with the network address and the port that
 * the activity chose, and binds the recorder's service, which waits idle for a recording and is bound afresh after
 * each; both bindings rank those processes with this one. Start also starts the reports of what only Java can read
 * (SystemReports), which Stop and the engine's own end stop first. Stop unbinds the gateway, waits until the gateway
 * has ended, and stops the engine. Once the engine has returned, for Stop or by itself, the service waits for a running
 * recording to close its files, unbinds the recorder, leaves the foreground, stops, and ends its process.
 */
public final class EngineService extends ProgramService {
    static final String ACTION_START = "scm.app.action.START";
    static final String ACTION_STOP = "scm.app.action.STOP";
    static final String EXTRA_HOST = "host";
    static final String EXTRA_PORT = "port";
    static final String EXTRA_IPV6 = "ipv6";

    private static final String CHANNEL = "engine";
    private static final int NOTIFICATION_ID = 1;
    /**
     * How long Stop waits for the gateway to end before it stops the engine: the gateway closes its pages' connections
     * and its server first, which takes well under this; the engine's stop then follows in any case.
     */
    private static final long GATEWAY_WAIT_MS = 5000;
    /**
     * How long the engine may take to return after its stop before the service ends its process anyway: the engine
     * returned within 0.1 to 0.6 s of its stop in every run on the test phone (Sections 159.12 to 159.16).
     */
    private static final long ENGINE_WAIT_MS = 10000;
    /**
     * How long a recording may take to end after the engine has returned before the service unbinds the recorder anyway:
     * a recorder ends once the engine's heartbeat has lapsed, which takes 0.5 s (engine_link_check), and then closes
     * its files.
     */
    private static final long RECORDER_WAIT_MS = 10000;
    /** The steps in which a wait looks again. */
    private static final long LOOK_MS = 100;

    private final Handler main = new Handler(Looper.getMainLooper());
    private boolean gatewayBound;
    private boolean recorderBound;
    private boolean stopping;
    /** Set on the engine's thread once the engine has returned: no new recorder is bound from then on. */
    private volatile boolean ending;

    /**
     * The reports of what only Java can read (Section 159.31), kept per process as the engine's run is (Section
     * 159.27), so that a Stop that reaches another object of this service still stops them.
     */
    private static final Object REPORTS = new Object();
    private static SystemReports reports;

    private final ServiceConnection gateway = new ServiceConnection() {
        @Override
        public void onServiceConnected(ComponentName name, IBinder binder) {}

        @Override
        public void onServiceDisconnected(ComponentName name) {
            // The gateway's process is gone while still bound, which it never does by itself (it ends only once
            // unbound): unbind, so that Android does not start the gateway again on its own.
            unbindGateway();
        }
    };

    private final ServiceConnection recorder = new ServiceConnection() {
        @Override
        public void onServiceConnected(ComponentName name, IBinder binder) {}

        @Override
        public void onServiceDisconnected(ComponentName name) {
            // The recorder's process ended after its recording: unbind, which keeps Android from starting it again
            // later on its own, and bind a fresh one at once, ready for the next recording.
            unbindRecorder();
            if (!stopping && !ending) bindRecorder();
        }
    };

    @Override
    String program() {
        return "engine";
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        final String action = intent != null ? intent.getAction() : null;
        if (ACTION_START.equals(action)) {
            // A service started with startForegroundService must enter the foreground soon after, at every start.
            if (!goForeground()) {
                stopSelf();
                return START_NOT_STICKY;
            }
            if (startProgram(new String[0])) {
                say("app: Start (the engine's service object " + id() + ")");
                bindGateway(intent);
                bindRecorder();  // idle until a recording takes it (Section 159.24)
                startReports();  // what only Java can read, once a second (Section 159.31)
            } else {
                say("app: Start again while the engine runs (service object " + id() + "); nothing new is started");
            }
        } else if (ACTION_STOP.equals(action)) {
            say("app: Stop (service object " + id() + "); the engine " +
                (!programStarted() ? "was not started in this process"
                 : programEnded()  ? "has returned already"
                                   : "runs"));
            stopAll();
        }
        return START_NOT_STICKY;
    }

    private boolean goForeground() {
        NotificationManager manager = getSystemService(NotificationManager.class);
        manager.createNotificationChannel(
            new NotificationChannel(CHANNEL, "Engine", NotificationManager.IMPORTANCE_LOW));
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class),
                                                       PendingIntent.FLAG_IMMUTABLE);
        Notification notification = new Notification.Builder(this, CHANNEL)
                                        .setSmallIcon(android.R.drawable.ic_btn_speak_now)
                                        .setContentTitle("Soundcard Lab Engine")
                                        .setContentText("Running")
                                        .setContentIntent(open)
                                        .setOngoing(true)
                                        .build();
        try {
            // The types as declared in the manifest. The microphone's type exists from API 30, where a foreground
            // service first needed it to record; API 29 knows the playback's only, and API 28 no types at all.
            if (Build.VERSION.SDK_INT >= 30) {
                startForeground(NOTIFICATION_ID, notification,
                                ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE
                                    | ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
            } else if (Build.VERSION.SDK_INT >= 29) {
                startForeground(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
            } else {
                startForeground(NOTIFICATION_ID, notification);
            }
            return true;
        } catch (RuntimeException e) {  // the microphone permission withdrawn, or a start from the background
            say("The app could not run the engine's service in the foreground: " + e);
            return false;
        }
    }

    private void bindGateway(Intent start) {
        Intent intent = new Intent(this, GatewayService.class);
        intent.putExtra(GatewayService.EXTRA_HOST, start.getStringExtra(EXTRA_HOST));
        intent.putExtra(GatewayService.EXTRA_PORT, start.getIntExtra(EXTRA_PORT, GatewayService.DEFAULT_PORT));
        intent.putExtra(GatewayService.EXTRA_IPV6, start.getBooleanExtra(EXTRA_IPV6, false));
        gatewayBound = bindService(intent, gateway, Context.BIND_AUTO_CREATE);
        if (!gatewayBound) say("The app could not start the gateway's service.");
    }

    private void unbindGateway() {
        if (!gatewayBound) return;
        gatewayBound = false;
        try {
            unbindService(gateway);
        } catch (IllegalArgumentException e) {
            // no longer bound
        }
    }

    private void bindRecorder() {
        if (recorderBound) return;
        recorderBound = bindService(new Intent(this, RecorderService.class), recorder, Context.BIND_AUTO_CREATE);
        if (!recorderBound) say("The app could not start the recorder's service.");
    }

    private void unbindRecorder() {
        if (!recorderBound) return;
        recorderBound = false;
        try {
            unbindService(recorder);
        } catch (IllegalArgumentException e) {
            // no longer bound
        }
    }

    /** Waits while the recorder's state says a recording runs in a process that is there, for at most RECORDER_WAIT_MS. */
    private void waitForRecording() {
        final File state = new AppFiles(this).state("recorder");
        final long until = SystemClock.uptimeMillis() + RECORDER_WAIT_MS;
        while (SystemClock.uptimeMillis() < until) {
            String[] words = AppFiles.read(state).trim().split("\\s+");
            boolean running = words.length > 1 && words[0].equals("running") && new File("/proc/" + words[1]).exists();
            if (!running) return;
            SystemClock.sleep(LOOK_MS);
        }
        say("A recording had not ended 10 s after the engine; the app no longer keeps the recorder's service.");
    }

    private void stopAll() {
        if (stopping) return;
        stopping = true;
        if (!programStarted()) {  // a Stop after the engine's process had ended: nothing runs here
            endLoneGateway();
            stopSelf();
            return;
        }
        stopReports();  // before the engine's stop
        say(gatewayBound ? "app: Stop: the gateway first" : "app: Stop: the gateway is not bound by this service object");
        unbindGateway();
        new Thread(new Runnable() {
            @Override
            public void run() {
                say(waitForGateway() ? "app: Stop: the gateway has ended"
                                     : "app: Stop: the gateway had not ended 5 s after its stop; the engine goes on");
                say(stopProgram() ? "app: Stop: the engine's stop is called"
                                  : "app: Stop: the engine's stop function was not found in this process");
                final long until = SystemClock.uptimeMillis() + ENGINE_WAIT_MS;
                while (!programEnded() && SystemClock.uptimeMillis() < until) SystemClock.sleep(LOOK_MS);
                if (!programEnded()) {
                    say("The engine had not returned 10 s after its stop; the app ends its process.");
                    endProcess();
                }
            }
        }, "stop").start();
    }

    /**
     * A Stop in a process where no engine runs, while the gateway's state says it runs in a process that is there: that
     * gateway outlived its engine, whose service no longer binds it, and nothing else would stop it, so its process is
     * ended (Section 159.55, claim 2). Android lets an app end only processes of its own user id.
     */
    private void endLoneGateway() {
        final String[] words = AppFiles.read(new AppFiles(this).state("gateway")).trim().split("\\s+");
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
     */
    private boolean waitForGateway() {
        final File state = new AppFiles(this).state("gateway");
        final long until = SystemClock.uptimeMillis() + GATEWAY_WAIT_MS;
        while (SystemClock.uptimeMillis() < until) {
            String[] words = AppFiles.read(state).trim().split("\\s+");
            boolean running = words.length > 1 && words[0].equals("running") && new File("/proc/" + words[1]).exists();
            if (!running) return true;
            SystemClock.sleep(LOOK_MS);
        }
        return false;
    }

    /** Starts the reports once in this process. */
    private void startReports() {
        synchronized (REPORTS) {
            if (reports != null) return;
            reports = new SystemReports(this);
            reports.start();
        }
    }

    /** Stops the reports, from any thread; nothing if they were never started. */
    private static void stopReports() {
        synchronized (REPORTS) {
            if (reports != null) reports.stop();
        }
    }

    @Override
    void onProgramEnded(int status) {
        // The engine has returned, for Stop or by itself (a page's Shutdown, say): no more reports.
        stopReports();
        // A recording that runs sees the engine gone and closes its files: wait for it here, on the engine's thread,
        // while the service still binds the recorder and stays in the foreground.
        ending = true;
        waitForRecording();
        main.post(new Runnable() {
            @Override
            public void run() {
                stopping = true;
                unbindGateway();  // the engine ended by itself: the gateway goes too
                unbindRecorder();
                stopForeground(STOP_FOREGROUND_REMOVE);
                stopSelf();
                main.postDelayed(new Runnable() {
                    @Override
                    public void run() {
                        endProcess();
                    }
                }, LOOK_MS);
            }
        });
    }
}

package scm.app;

import android.content.Intent;
import android.os.Binder;
import android.os.IBinder;

import java.util.ArrayList;
import java.util.List;

/**
 * The gateway's service, in the app's process ":gateway" (framework_plan.md, Sections 159.10, 159.17 and 159.23). It
 * lives while the engine's service binds it, which ranks its process with the engine's: the binding starts the gateway
 * with the network address and the port chosen in the activity and the pages unpacked from the APK, and the unbinding
 * stops it. The process ends once the gateway has returned and nothing binds the service; a gateway that returned by
 * itself (a port it could not take, say) waits for the unbinding, so that Android does not start it again.
 */
public final class GatewayService extends ProgramService {
    static final String EXTRA_HOST = "host";
    static final String EXTRA_PORT = "port";
    /** The gateway's own default port (gateway/src/main.cpp). */
    static final int DEFAULT_PORT = 8765;

    private boolean unbound;

    @Override
    String program() {
        return "gateway";
    }

    /** The recorder's socket: the gateway hands recordings to the app's recorder service (Section 159.24). */
    @Override
    String[] extraEnvironment() {
        return new String[] {"SCM_APP_RECORDER=" + RecorderService.SOCKET};
    }

    @Override
    public IBinder onBind(Intent intent) {
        final AppFiles files = new AppFiles(this);
        final String unpacked = Pages.unpack(this, files);
        final List<String> args = new ArrayList<>();
        final String host = intent.getStringExtra(EXTRA_HOST);
        if (host != null && !host.isEmpty()) {
            args.add("--host");
            args.add(host);
        }
        args.add("--port");
        args.add(Integer.toString(intent.getIntExtra(EXTRA_PORT, DEFAULT_PORT)));
        args.add("--web");
        args.add(files.web.getPath());
        startProgram(args.toArray(new String[0]));
        if (unpacked != null) say(unpacked);  // after startProgram, which starts the console afresh
        return new Binder();
    }

    @Override
    public boolean onUnbind(Intent intent) {
        synchronized (this) {
            unbound = true;
        }
        say(stopProgram() ? "app: the engine's service let the gateway go; the gateway's stop is called"
                          : "app: the engine's service let the gateway go; the gateway's stop function was not found");
        if (programEnded()) endProcess();
        return false;
    }

    @Override
    void onProgramEnded(int status) {
        final boolean done;
        synchronized (this) {
            done = unbound;
        }
        if (done) endProcess();
    }
}

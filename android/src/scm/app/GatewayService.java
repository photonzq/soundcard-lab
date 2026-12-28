package scm.app;

import android.content.Context;
import android.content.Intent;
import android.net.nsd.NsdManager;
import android.net.nsd.NsdServiceInfo;
import android.os.Binder;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.provider.Settings;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/**
 * The gateway's service, in the app's process ":gateway" (framework_plan.md, Sections 159.10, 159.17 and 159.23). It
 * lives while the engine's service binds it, which ranks its process with the engine's: the binding starts the gateway
 * with the network address and the port chosen in the activity and the pages unpacked from the APK, and the unbinding
 * stops it. The process ends once the gateway has returned and nothing binds the service; a gateway that returned by
 * itself (a port it could not take, say) waits for the unbinding, so that Android does not start it again.
 *
 * It also announces the gateway on the network (Section 159.37): the NDK has no mDNS interface, so the gateway hands
 * its request, the instance name and the port it took, to this service, which registers it with Android's responder
 * through NsdManager and withdraws it when the gateway withdraws it or the service is let go.
 */
public final class GatewayService extends ProgramService {
    static final String EXTRA_HOST = "host";
    static final String EXTRA_PORT = "port";
    /** Whether the gateway takes IPv6 as well (--ipv6), for every network or this phone only (Section 159.37). */
    static final String EXTRA_IPV6 = "ipv6";
    /** How often the service looks for the gateway's request to be announced or withdrawn. */
    private static final long ANNOUNCE_POLL_MS = 500;
    /** The gateway's own default port (gateway/src/main.cpp). */
    static final int DEFAULT_PORT = 8765;

    private boolean unbound;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private NsdManager nsd;
    private NsdManager.RegistrationListener registration;  // the registration made, or null
    // written by NsdManager's callbacks on NsdManager's own thread and by register() on the main thread (Section 159.55)
    private volatile String announcedName = "";
    private boolean announcing;
    private boolean announceTried;  // the request standing was registered once, or failed once: not tried again

    @Override
    String program() {
        return "gateway";
    }

    /**
     * The recorder's socket: the gateway hands recordings to the app's recorder service (Section 159.24). The
     * announcement (Section 159.37): SCM_APP_ANNOUNCES tells the gateway that this service registers its request, and
     * SCM_DEVICE_NAME is the name the user gave the phone, the HOST of the instance name "soundcardlab on HOST".
     */
    @Override
    String[] extraEnvironment() {
        return new String[] {"SCM_APP_RECORDER=" + RecorderService.SOCKET, "SCM_APP_ANNOUNCES=1",
                             "SCM_DEVICE_NAME=" + deviceName()};
    }

    /** The name the user gave the phone in Android's settings, else its model's name; tabs and line ends as spaces. */
    private String deviceName() {
        String name = Settings.Global.getString(getContentResolver(), Settings.Global.DEVICE_NAME);
        if (name == null || name.trim().isEmpty()) name = Build.MODEL;
        return name == null ? "" : name.replaceAll("[\\t\\r\\n]", " ").trim();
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
        if (intent.getBooleanExtra(EXTRA_IPV6, false)) args.add("--ipv6");
        args.add("--port");
        args.add(Integer.toString(intent.getIntExtra(EXTRA_PORT, DEFAULT_PORT)));
        args.add("--web");
        args.add(files.web.getPath());
        if (startProgram(args.toArray(new String[0]))) {
            announcing = true;
            handler.post(announcePoll);
        }
        if (unpacked != null) say(unpacked);  // after startProgram, which starts the console afresh
        return new Binder();
    }

    // ---- the announcement (Section 159.37) -------------------------------------------------------------------------

    /** Registers the gateway's request when one stands and withdraws the registration when it no longer does. */
    private final Runnable announcePoll = new Runnable() {
        @Override
        public void run() {
            if (!announcing) return;
            final byte[] request = Bridge.gatewayAnnounceRequest();
            if (request != null && registration == null && !announceTried) {
                announceTried = true;
                register(new String(request, StandardCharsets.UTF_8));
            } else if (request == null) {
                announceTried = false;
                if (registration != null) withdraw();
            }
            if (programEnded()) {
                announcing = false;
                withdraw();
                return;
            }
            handler.postDelayed(this, ANNOUNCE_POLL_MS);
        }
    };

    /** "PORT\tNAME": the service _http._tcp with the TXT entries of the computers' gateways (announce.h). */
    private void register(String request) {
        final int tab = request.indexOf('\t');
        if (tab <= 0) return;
        final int port;
        try {
            port = Integer.parseInt(request.substring(0, tab));
        } catch (NumberFormatException e) {
            return;
        }
        final String name = request.substring(tab + 1);
        final NsdServiceInfo info = new NsdServiceInfo();
        info.setServiceName(name);
        info.setServiceType("_http._tcp");
        info.setPort(port);
        info.setAttribute("txtvers", "1");
        info.setAttribute("path", "/");
        if (nsd == null) nsd = (NsdManager) getSystemService(Context.NSD_SERVICE);
        final NsdManager.RegistrationListener listener = new NsdManager.RegistrationListener() {
            @Override
            public void onServiceRegistered(NsdServiceInfo registered) {
                final String got = registered.getServiceName() != null ? registered.getServiceName() : name;
                announcedName = got;
                Bridge.gatewayAnnounceOutcome(1, got.getBytes(StandardCharsets.UTF_8), new byte[0]);
            }

            @Override
            public void onRegistrationFailed(NsdServiceInfo failed, int error) {
                final String reason = "Android's responder refused the registration (NsdManager error " + error + ")";
                Bridge.gatewayAnnounceOutcome(2, new byte[0], reason.getBytes(StandardCharsets.UTF_8));
                // NsdManager has dropped this listener: forget it, on the main thread, which alone uses the field, so
                // that a later withdrawal does not unregister it (Section 159.55, claim 7)
                final NsdManager.RegistrationListener refused = this;
                handler.post(new Runnable() {
                    @Override
                    public void run() {
                        if (registration == refused) registration = null;
                    }
                });
            }

            @Override
            public void onServiceUnregistered(NsdServiceInfo gone) {
                say("app: mDNS: \"" + announcedName + "\" is withdrawn from the network");
            }

            @Override
            public void onUnregistrationFailed(NsdServiceInfo gone, int error) {
                say("app: mDNS: Android's responder did not withdraw \"" + announcedName + "\" (NsdManager error "
                    + error + "); it goes when the app's process ends");
            }
        };
        if (nsd == null) {
            Bridge.gatewayAnnounceOutcome(2, new byte[0],
                                          "Android gave the app no NsdManager".getBytes(StandardCharsets.UTF_8));
            return;
        }
        registration = listener;
        announcedName = name;
        try {
            nsd.registerService(info, NsdManager.PROTOCOL_DNS_SD, listener);
        } catch (RuntimeException e) {
            registration = null;
            Bridge.gatewayAnnounceOutcome(2, new byte[0],
                                          ("NsdManager refused the request: " + e).getBytes(StandardCharsets.UTF_8));
        }
    }

    /** Withdraws the registration, if one was made. */
    private void withdraw() {
        if (registration == null || nsd == null) return;
        final NsdManager.RegistrationListener listener = registration;
        registration = null;
        try {
            nsd.unregisterService(listener);
        } catch (RuntimeException e) {
            say("app: mDNS: the registration could not be withdrawn: " + e);
        }
    }

    @Override
    public boolean onUnbind(Intent intent) {
        synchronized (this) {
            unbound = true;
        }
        announcing = false;
        handler.removeCallbacks(announcePoll);
        withdraw();
        say(stopProgram() ? "app: the engine's service let the gateway go; the gateway's stop is called"
                          : "app: the engine's service let the gateway go before the gateway had started; its stop is "
                            + "called again until it returns");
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

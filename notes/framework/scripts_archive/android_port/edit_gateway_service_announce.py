"""One-off edit, kept in the archive (plan Section 159.37): the gateway's service in the app registers the gateway's
announcement with NsdManager, passes --ipv6 when the activity asks for it, and gives the gateway SCM_APP_ANNOUNCES and
SCM_DEVICE_NAME. Writes nothing unless every anchor occurs once. Argument: the repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "android" / "src" / "scm" / "app" / "GatewayService.java"
t = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in t else "\n"
s = t.replace("\r\n", "\n")
edits = [
("""import android.content.Intent;
import android.os.Binder;
import android.os.IBinder;

import java.util.ArrayList;
import java.util.List;
""", """import android.content.Context;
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
"""),
(""" * itself (a port it could not take, say) waits for the unbinding, so that Android does not start it again.
 */""", """ * itself (a port it could not take, say) waits for the unbinding, so that Android does not start it again.
 *
 * It also announces the gateway on the network (Section 159.37): the NDK has no mDNS interface, so the gateway hands
 * its request, the instance name and the port it took, to this service, which registers it with Android's responder
 * through NsdManager and withdraws it when the gateway withdraws it or the service is let go.
 */"""),
("""    static final String EXTRA_PORT = "port";
""", """    static final String EXTRA_PORT = "port";
    /** Whether the gateway takes IPv6 as well (--ipv6), for every network or this phone only (Section 159.37). */
    static final String EXTRA_IPV6 = "ipv6";
    /** How often the service looks for the gateway's request to be announced or withdrawn. */
    private static final long ANNOUNCE_POLL_MS = 500;
"""),
("""    private boolean unbound;
""", """    private boolean unbound;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private NsdManager nsd;
    private NsdManager.RegistrationListener registration;  // the registration made, or null
    private String announcedName = "";
    private boolean announcing;
"""),
("""    /** The recorder's socket: the gateway hands recordings to the app's recorder service (Section 159.24). */
    @Override
    String[] extraEnvironment() {
        return new String[] {"SCM_APP_RECORDER=" + RecorderService.SOCKET};
    }
""", """    /**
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
        return name == null ? "" : name.replaceAll("[\\\\t\\\\r\\\\n]", " ").trim();
    }
"""),
("""        args.add("--port");
        args.add(Integer.toString(intent.getIntExtra(EXTRA_PORT, DEFAULT_PORT)));
        args.add("--web");
        args.add(files.web.getPath());
        startProgram(args.toArray(new String[0]));
        if (unpacked != null) say(unpacked);  // after startProgram, which starts the console afresh
        return new Binder();
    }
""", """        if (intent.getBooleanExtra(EXTRA_IPV6, false)) args.add("--ipv6");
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
            if (request != null && registration == null) register(new String(request, StandardCharsets.UTF_8));
            else if (request == null && registration != null) withdraw();
            if (programEnded()) {
                announcing = false;
                withdraw();
                return;
            }
            handler.postDelayed(this, ANNOUNCE_POLL_MS);
        }
    };

    /** "PORT\\tNAME": the service _http._tcp with the TXT entries of the computers' gateways (announce.h). */
    private void register(String request) {
        final int tab = request.indexOf('\\t');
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
            }

            @Override
            public void onServiceUnregistered(NsdServiceInfo gone) {
                say("app: mDNS: \\"" + announcedName + "\\" is withdrawn from the network");
            }

            @Override
            public void onUnregistrationFailed(NsdServiceInfo gone, int error) {
                say("app: mDNS: Android's responder did not withdraw \\"" + announcedName + "\\" (NsdManager error "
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
"""),
("""    @Override
    public boolean onUnbind(Intent intent) {
        synchronized (this) {
            unbound = true;
        }
""", """    @Override
    public boolean onUnbind(Intent intent) {
        synchronized (this) {
            unbound = true;
        }
        announcing = false;
        handler.removeCallbacks(announcePoll);
        withdraw();
"""),
]
for old, new in edits:
    if s.count(old) != 1:
        sys.exit("anchor not found once: " + old[:70])
for old, new in edits:
    s = s.replace(old, new)
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("GatewayService.java edited")

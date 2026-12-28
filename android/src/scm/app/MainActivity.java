package scm.app;

import android.Manifest;
import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The app's one activity (framework_plan.md, Sections 159.7, 159.17 and 159.23): the network and the port that the
 * gateway listens on, chosen before Start; Start and Stop; the address at which a computer on the same network opens
 * the pages, in large type once the gateway listens, where a long press copies it; the programs' states; and the
 * console, with the programs' lines as they come. The programs run in the services' own processes, so the activity
 * may close and open again without stopping them.
 */
public final class MainActivity extends Activity {
    private static final int PERMISSION_REQUEST = 1;
    /** How often the activity reads the programs' logs and states: often enough that a line shows at once. */
    private static final long POLL_MS = 250;
    /** The console's length: the newest 2000 lines, the rest stays in the logs until the next Start. */
    private static final int CONSOLE_LINES = 2000;
    /** The lowest port that Linux lets a program without privileges listen on (ip_unprivileged_port_start). */
    private static final int LOWEST_PORT = 1024;
    /** The gateway's line with an address of the pages, "open http://ADDRESS:PORT/" (gateway/src/main.cpp). */
    private static final Pattern PAGE_ADDRESS = Pattern.compile("\\bopen (https?://\\S+)");
    /**
     * The gateway's line with the pages' addresses on the network when it listens on every network, "on the network:
     * http://ADDRESS:PORT/  ..." (page_address_lines in gateway/src/net_addresses.cpp), whose "open" line gives
     * 127.0.0.1 alone; and a link within it.
     */
    private static final Pattern NETWORK_LINE = Pattern.compile("\\bon the network: (.*)");
    private static final Pattern LINK = Pattern.compile("https?://\\S+");
    /**
     * The gateway's lines with the name announced by mDNS (gateway/src/announce.cpp): 'mDNS: "NAME" is announced on
     * the network', or, after a conflict, '...; announced as "NAME"' (Section 159.37).
     */
    private static final Pattern ANNOUNCED = Pattern.compile("mDNS: \"(.*)\" is announced on the network");
    private static final Pattern RENAMED = Pattern.compile("mDNS: .*; announced as \"(.*)\"");

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final List<Choice> choices = new ArrayList<>();
    private final ArrayDeque<String> lines = new ArrayDeque<>();
    private final List<String> pageAddresses = new ArrayList<>();
    /** Whether the gateway said that it listens on every network (its line "on the network: ..."). */
    private boolean everyNetwork;
    private final Tail engineLog = new Tail();
    private final Tail gatewayLog = new Tail();
    private String engineRun = "";
    private String gatewayRun = "";
    private SharedPreferences settings;
    private AppFiles files;
    private LinearLayout root;
    private Spinner network;
    private CheckBox ipv6;
    /** The key of the network choice the IPv6 tickbox was last set for; null before the first (followIpv6). */
    private String ipv6SetFor;
    private EditText port;
    private Button start;
    private Button stop;
    private TextView address;
    /** The pages' addresses in large type, one line each, or "- Not running -" (the user's choice). */
    private LinearLayout bigAddress;
    /** The links that bigAddress shows, so that it is built again only when they change; null before the first. */
    private String bigShown;
    private TextView states;
    private TextView console;
    private ScrollView scroll;
    private boolean polling;
    private boolean gatewayRunning;
    private String pendingHost;
    private int pendingPort;
    private boolean pendingIpv6;
    private String announced = "";  // the name the gateway's announcement went out under, or empty

    /** A network the gateway may listen on, by its key in the settings. */
    private static final class Choice {
        final String key;    // "if:NAME" for an interface, "any" or "local"
        final String label;  // as the list shows it
        final String host;   // the address the gateway is given

        Choice(String key, String label, String host) {
            this.key = key;
            this.label = label;
            this.host = host;
        }

        @Override
        public String toString() {
            return label;
        }
    }

    private final Runnable poll = new Runnable() {
        @Override
        public void run() {
            refresh();
            if (polling) handler.postDelayed(this, POLL_MS);
        }
    };

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        settings = getSharedPreferences("settings", MODE_PRIVATE);
        files = new AppFiles(this);
        final int pad = dp(12);
        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(pad, pad, pad, pad);

        LinearLayout row = row();
        row.addView(label("Network"));
        network = new Spinner(this);
        row.addView(network, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        root.addView(row);

        row = row();
        ipv6 = new CheckBox(this);
        ipv6.setText("IPv6 as well");  // for every network and this phone only, as the gateway's --ipv6 takes it
        row.addView(ipv6);
        root.addView(row);

        row = row();
        row.addView(label("Port"));
        port = new EditText(this);
        port.setInputType(InputType.TYPE_CLASS_NUMBER);
        port.setEms(5);
        port.setSingleLine(true);
        row.addView(port);
        CheckBox screen = new CheckBox(this);
        screen.setText("Keep the screen on");
        row.addView(screen);
        root.addView(row);

        row = row();
        start = new Button(this);
        start.setText("Start");
        stop = new Button(this);
        stop.setText("Stop");
        row.addView(start);
        row.addView(stop);
        root.addView(row);

        bigAddress = new LinearLayout(this);
        bigAddress.setOrientation(LinearLayout.VERTICAL);
        bigAddress.setPadding(0, dp(8), 0, dp(8));
        root.addView(bigAddress, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                                                               ViewGroup.LayoutParams.WRAP_CONTENT));
        address = new TextView(this);
        address.setTextIsSelectable(true);
        root.addView(address);
        states = new TextView(this);
        root.addView(states);

        scroll = new ScrollView(this);
        console = new TextView(this);
        console.setTypeface(Typeface.MONOSPACE);
        console.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        console.setTextIsSelectable(true);
        scroll.addView(console);
        root.addView(scroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        // From API 35 an app's window reaches under the system's bars; the bars' room, and the keyboard's, become
        // padding, so that no control lies under them.
        root.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override
            public WindowInsets onApplyWindowInsets(View v, WindowInsets insets) {
                int left, top, right, bottom;
                if (Build.VERSION.SDK_INT >= 30) {
                    android.graphics.Insets i = insets.getInsets(WindowInsets.Type.systemBars()
                                                                 | WindowInsets.Type.displayCutout()
                                                                 | WindowInsets.Type.ime());
                    left = i.left;
                    top = i.top;
                    right = i.right;
                    bottom = i.bottom;
                } else {
                    final int[] old = systemWindowInsets(insets);
                    left = old[0];
                    top = old[1];
                    right = old[2];
                    bottom = old[3];
                }
                v.setPadding(pad + left, pad + top, pad + right, pad + bottom);
                return insets;
            }
        });
        setContentView(root);

        port.setText(Integer.toString(settings.getInt("port", GatewayService.DEFAULT_PORT)));
        port.addTextChangedListener(new TextWatcher() {
            @Override
            public void beforeTextChanged(CharSequence s, int a, int b, int c) {}

            @Override
            public void onTextChanged(CharSequence s, int a, int b, int c) {}

            @Override
            public void afterTextChanged(Editable s) {
                showAddress(gatewayRunning);
            }
        });
        network.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override
            public void onItemSelected(AdapterView<?> parent, View view, int position, long id) {
                followIpv6(selected());
                showAddress(gatewayRunning);
            }

            @Override
            public void onNothingSelected(AdapterView<?> parent) {}
        });
        ipv6.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton button, boolean on) {
                // kept only where the choice takes IPv6: the tickbox unticked for one interface is not the user's
                if (ipv6Allowed(selected())) settings.edit().putBoolean("ipv6", on).apply();
                showAddress(gatewayRunning);
            }
        });
        screen.setChecked(settings.getBoolean("screen", false));
        root.setKeepScreenOn(screen.isChecked());
        screen.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton button, boolean on) {
                root.setKeepScreenOn(on);  // the activity's view only, as Section 159.7 asks; no permission needed
                settings.edit().putBoolean("screen", on).apply();
            }
        });
        start.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                startPressed();
            }
        });
        stop.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                say("Stop pressed");
                startService(new Intent(MainActivity.this, EngineService.class).setAction(EngineService.ACTION_STOP));
            }
        });
    }

    @Override
    protected void onResume() {
        super.onResume();
        fillNetworks();
        polling = true;
        handler.post(poll);
    }

    @Override
    protected void onPause() {
        polling = false;
        handler.removeCallbacks(poll);
        super.onPause();
    }

    // ---- the network and the port ----------------------------------------------------------------------------------

    /** The interfaces that are up with an IPv4 address, then every network and this phone alone. */
    private static List<Choice> networks() {
        final List<Choice> out = new ArrayList<>();
        try {
            for (NetworkInterface ni : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!ni.isUp() || ni.isLoopback()) continue;
                for (InetAddress a : Collections.list(ni.getInetAddresses())) {
                    if (a instanceof Inet4Address) {
                        out.add(new Choice("if:" + ni.getName(), ni.getName() + "  " + a.getHostAddress(),
                                           a.getHostAddress()));
                        break;
                    }
                }
            }
        } catch (Exception e) {
            // no list of interfaces: the two choices below remain
        }
        out.add(new Choice("any", "every network  0.0.0.0", "0.0.0.0"));
        out.add(new Choice("local", "this phone only  127.0.0.1", "127.0.0.1"));
        return out;
    }

    /** Fills the list afresh, keeping the choice: the one saved, else the first Wi-Fi interface, else the first. */
    private void fillNetworks() {
        final Choice current = selected();
        final String key = current != null ? current.key : settings.getString("network", "");
        choices.clear();
        choices.addAll(networks());
        int index = -1;
        for (int i = 0; i < choices.size(); ++i) {
            if (choices.get(i).key.equals(key)) index = i;
        }
        for (int i = 0; i < choices.size() && index < 0; ++i) {
            if (choices.get(i).key.startsWith("if:wlan")) index = i;
        }
        ArrayAdapter<Choice> adapter = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item, choices);
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        network.setAdapter(adapter);
        network.setSelection(Math.max(index, 0));
    }

    private Choice selected() {
        final int i = network != null ? network.getSelectedItemPosition() : -1;
        return i >= 0 && i < choices.size() ? choices.get(i) : null;
    }

    /**
     * Whether IPv6 can be added to the choice: the gateway adds it to every network and to this phone only, and refuses
     * --ipv6 with the IPv4 address of one interface (listen_address.h).
     */
    private static boolean ipv6Allowed(Choice c) {
        return c != null && (c.key.equals("any") || c.key.equals("local"));
    }

    /**
     * Sets the IPv6 tickbox for the network choice, as the user asked: greyed and unticked where the choice cannot take
     * IPv6 (one interface's IPv4 address), enabled and ticked, the default, where it can (every network, this phone
     * only). It is set only when the choice changes, so that the user's untick stands while the choice does; for the
     * first choice shown, the saved value counts, ticked where none is saved.
     */
    private void followIpv6(Choice c) {
        final boolean allowed = ipv6Allowed(c);
        final String key = c != null ? c.key : "";
        if (!key.equals(ipv6SetFor)) {
            final boolean first = ipv6SetFor == null;
            ipv6SetFor = key;
            ipv6.setChecked(allowed && (!first || settings.getBoolean("ipv6", true)));
        }
        ipv6.setEnabled(!gatewayRunning && allowed);
    }

    /** IPv6 asked for and possible with the choice. */
    private boolean ipv6Taken(Choice c) {
        return ipv6.isChecked() && ipv6Allowed(c);
    }

    /** The port typed, or -1. */
    private int portTyped() {
        try {
            return Integer.parseInt(port.getText().toString().trim());
        } catch (NumberFormatException e) {
            return -1;
        }
    }

    /** The chosen interface's IPv4 address as it is now, which may have changed since the list was filled. */
    private static String hostNow(Choice c) {
        if (!c.key.startsWith("if:")) return c.host;
        for (Choice n : networks()) {
            if (n.key.equals(c.key)) return n.host;
        }
        return null;
    }

    // ---- Start and Stop --------------------------------------------------------------------------------------------

    private void startPressed() {
        say("Start pressed");
        final int p = portTyped();
        if (p < LOWEST_PORT || p > 65535) {
            say("The port must be a number from " + LOWEST_PORT + " to 65535.");
            return;
        }
        final Choice c = selected();
        final String host = c != null ? hostNow(c) : null;
        if (host == null) {
            say((c != null ? c.label : "The network") + " has no IPv4 address now; choose another network.");
            fillNetworks();
            return;
        }
        settings.edit().putInt("port", p).putString("network", c.key).apply();
        pendingHost = host;
        pendingPort = p;
        pendingIpv6 = ipv6Taken(c);
        // The microphone, which the engine needs, and from Android 13 the notifications, without which the engine's
        // notification is not shown in the drawer (Section 159.55): asked for once only, so that a user who said no is
        // not asked at every Start; Android's settings for the app can allow them later.
        final List<String> ask = new ArrayList<>();
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
            ask.add(Manifest.permission.RECORD_AUDIO);
        if (Build.VERSION.SDK_INT >= 33 && !settings.getBoolean("notificationsAsked", false)
            && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            ask.add(Manifest.permission.POST_NOTIFICATIONS);
            settings.edit().putBoolean("notificationsAsked", true).apply();
        }
        if (!ask.isEmpty()) {
            requestPermissions(ask.toArray(new String[0]), PERMISSION_REQUEST);
            return;
        }
        startPrograms();
    }

    @Override
    public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        if (request != PERMISSION_REQUEST) return;
        // Start goes on with the microphone, whatever the answer about the notifications
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) startPrograms();
        else say("The engine needs the microphone; Start asks for it again.");
    }

    private void startPrograms() {
        pageAddresses.clear();
        everyNetwork = false;
        announced = "";
        startForegroundService(new Intent(this, EngineService.class)
                                   .setAction(EngineService.ACTION_START)
                                   .putExtra(EngineService.EXTRA_HOST, pendingHost)
                                   .putExtra(EngineService.EXTRA_PORT, pendingPort)
                                   .putExtra(EngineService.EXTRA_IPV6, pendingIpv6));
    }

    // ---- the states, the address and the console -------------------------------------------------------------------

    /**
     * A program's state file read: whether it runs, its run's id (its process), the text shown, and the process of a
     * state that says running where this activity cannot see that process.
     */
    private static final class State {
        final boolean running;
        final String run;
        final String text;
        final String unseen;

        State(boolean running, String run, String text, String unseen) {
            this.running = running;
            this.run = run;
            this.text = text;
            this.unseen = unseen;
        }

        static State of(File file) {
            final String s = AppFiles.read(file).trim();
            if (s.isEmpty()) return new State(false, "", "not started", "");
            final String[] w = s.split("\\s+");
            if (w[0].equals("running") && w.length > 1) {
                if (new File("/proc/" + w[1]).exists()) return new State(true, w[1], "running", "");
                return new State(false, w[1], "ended, its process gone", w[1]);
            }
            if (w[0].equals("ended") && w.length > 1) return new State(false, "", "ended, status " + w[1], "");
            return new State(false, "", s, "");
        }
    }

    private String engineUnseen = "";
    private String gatewayUnseen = "";

    private void refresh() {
        final State engine = State.of(files.state("engine"));
        final State gateway = State.of(files.state("gateway"));
        // A state that says running in a process this activity cannot see: said once per process, since Start and
        // Stop follow what the activity sees.
        if (!engine.unseen.isEmpty() && !engine.unseen.equals(engineUnseen))
            say("the engine's state says running in process " + engine.unseen + ", which the activity does not find "
                + "under /proc");
        engineUnseen = engine.unseen;
        if (!gateway.unseen.isEmpty() && !gateway.unseen.equals(gatewayUnseen))
            say("the gateway's state says running in process " + gateway.unseen + ", which the activity does not find "
                + "under /proc");
        gatewayUnseen = gateway.unseen;
        // A new run's log starts empty: read it from its start.
        if (engine.running && !engine.run.equals(engineRun)) {
            if (!lines.isEmpty()) say("a new run (the engine's process " + engine.run + ")");
            engineRun = engine.run;
            engineLog.reset();
        }
        if (gateway.running && !gateway.run.equals(gatewayRun)) {
            gatewayRun = gateway.run;
            gatewayLog.reset();
            pageAddresses.clear();
            everyNetwork = false;
            announced = "";
        }
        show(engineLog.read(files.log("engine")), "engine");
        show(gatewayLog.read(files.log("gateway")), "gateway");
        final boolean running = engine.running || gateway.running;
        start.setEnabled(!running);
        stop.setEnabled(running);
        network.setEnabled(!running);
        ipv6.setEnabled(!running && ipv6Allowed(selected()));
        port.setEnabled(!running);
        states.setText("Engine: " + engine.text + "    Gateway: " + gateway.text + "    Recorder: " +
                       recorderText(engine.running));
        gatewayRunning = gateway.running;
        showAddress(gatewayRunning);
    }

    /**
     * The recorder's service (Section 159.24): ready while it waits for a recording, recording while one runs, and
     * between the two, while the engine runs, a fresh service on its way.
     */
    private String recorderText(boolean engineRunning) {
        final String[] w = AppFiles.read(files.state("recorder")).trim().split("\\s+");
        final boolean there = w.length > 1 && new File("/proc/" + w[1]).exists();
        if (there && w[0].equals("idle")) return "ready";
        if (there && w[0].equals("running")) return "recording";
        return engineRunning ? "starting" : "not running";
    }

    /**
     * The pages' address: in the large block from the gateway's own lines while it runs, with this line keeping only
     * the name announced by mDNS-SD (the user's choice, the large block showing the addresses); else on this line what
     * the chosen network and port will give.
     */
    private void showAddress(boolean gatewayRunning) {
        final List<String> shown = gatewayRunning ? pagesShown() : Collections.<String>emptyList();
        showBigAddress(shown);
        if (!shown.isEmpty()) {
            address.setText(announced.isEmpty() ? "" : "Announced by mDNS-SD as \"" + announced + "\"");
            return;
        }
        final Choice c = selected();
        final int p = portTyped();
        if (c == null || p <= 0) {
            address.setText("");
            return;
        }
        if (c.key.equals("any")) {
            final List<String> all = new ArrayList<>();
            for (Choice n : choices) {
                if (n.key.startsWith("if:")) all.add("http://" + n.host + ":" + p + "/");
            }
            address.setText("Pages, once started: " + join(all, "   ") + (ipv6Taken(c) ? ", and on IPv6" : ""));
        } else if (c.key.equals("local")) {
            address.setText("Pages, once started: http://127.0.0.1:" + p + "/"
                            + (ipv6Taken(c) ? " or http://[::1]:" + p + "/" : "") + " (on this phone only)");
        } else {
            address.setText("Pages, once started: http://" + c.host + ":" + p + "/");
        }
    }

    /** Adds a link of the pages that the gateway gave, once. */
    private void addPage(String link) {
        if (!pageAddresses.contains(link)) pageAddresses.add(link);
    }

    /** Whether a link of the pages names this phone itself: 127.x.x.x, [::1] or localhost. */
    private static boolean isLoopback(String link) {
        final String h = link.replaceFirst("^https?://", "");
        return h.startsWith("127.") || h.startsWith("[::1]") || h.startsWith("localhost");
    }

    /**
     * The pages' links to show, by the user's rule that 127.0.0.1 is never shown alone while another address is there:
     * the gateway's links without the loopback ones wherever another is among them; where the gateway listens on every
     * network but gave none of its own on the network, the phone's IPv4 addresses that the network list holds, at the
     * gateway's port; and the loopback link only where nothing else is there, as for "this phone only".
     */
    private List<String> pagesShown() {
        final List<String> out = new ArrayList<>();
        for (String link : pageAddresses) {
            if (!isLoopback(link)) out.add(link);
        }
        if (out.isEmpty() && !pageAddresses.isEmpty() && everyNetwork) {
            final String hostPort = pageAddresses.get(0).replaceFirst("^https?://", "").replaceFirst("/$", "");
            final String portText = hostPort.substring(hostPort.lastIndexOf(':') + 1);
            for (Choice n : choices) {
                if (n.key.startsWith("if:")) out.add("http://" + n.host + ":" + portText + "/");
            }
        }
        return out.isEmpty() ? new ArrayList<>(pageAddresses) : out;
    }

    /**
     * The pages' addresses in large type while the gateway listens, one line each, the address and the port without
     * the link's scheme; "- Not running -" otherwise, so that the block keeps its place (the user's choices). A long
     * press on a line copies its whole link and says so.
     */
    private void showBigAddress(List<String> links) {
        final String key = join(links, "\n");
        if (key.equals(bigShown)) return;
        bigShown = key;
        bigAddress.removeAllViews();
        if (links.isEmpty()) {
            final TextView t = bigLine("- Not running -");
            t.setAlpha(0.6f);
            bigAddress.addView(t, bigLineParams());
            return;
        }
        for (final String link : links) {
            final TextView t = bigLine(link.replaceFirst("^https?://", "").replaceFirst("/$", ""));
            t.setOnLongClickListener(new View.OnLongClickListener() {
                @Override
                public boolean onLongClick(View v) {
                    final ClipboardManager clipboard = getSystemService(ClipboardManager.class);
                    if (clipboard != null) clipboard.setPrimaryClip(ClipData.newPlainText("Pages", link));
                    Toast.makeText(MainActivity.this, "Address copied", Toast.LENGTH_SHORT).show();
                    return true;
                }
            });
            bigAddress.addView(t, bigLineParams());
        }
    }

    /**
     * A line of the large block: bold and centred, on one line, as large as its width allows from 34 sp down to 14 sp
     * (TextView's uniform autosizing, API 26), so that a long address, an IPv6 one say, still fits.
     */
    private TextView bigLine(String text) {
        final TextView t = new TextView(this);
        t.setText(text);
        t.setTextColor(Color.WHITE);  // the user's choice, on the dark Theme.DeviceDefault
        t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setGravity(Gravity.CENTER);
        t.setMaxLines(1);
        t.setAutoSizeTextTypeUniformWithConfiguration(14, 34, 1, TypedValue.COMPLEX_UNIT_SP);
        return t;
    }

    /** A large line's room: the whole width and a fixed height, which autosizing needs to fit the text into. */
    private LinearLayout.LayoutParams bigLineParams() {
        return new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(52));
    }

    /** Appends a program's lines, tagged with its name where the line has no tag of its own, and keeps the end in view. */
    private void show(List<String> in, String program) {
        if (in.isEmpty()) return;
        final boolean atEnd = scroll.getScrollY() + scroll.getHeight() >= console.getHeight() - dp(24);
        final StringBuilder added = new StringBuilder();
        for (String line : in) {
            final String shown = line.contains("[" + program + "]") ? line : program + ": " + line;
            lines.addLast(shown);
            added.append(shown).append('\n');
            if (program.equals("gateway")) {
                final Matcher m = PAGE_ADDRESS.matcher(line);
                if (m.find()) addPage(m.group(1));
                final Matcher n = NETWORK_LINE.matcher(line);
                if (n.find()) {
                    everyNetwork = true;
                    final Matcher u = LINK.matcher(n.group(1));
                    while (u.find()) addPage(u.group());
                }
                final Matcher a = ANNOUNCED.matcher(line);
                final Matcher r = RENAMED.matcher(line);
                if (a.find()) announced = a.group(1);
                else if (r.find()) announced = r.group(1);
            }
        }
        if (lines.size() > CONSOLE_LINES + CONSOLE_LINES / 4) {
            while (lines.size() > CONSOLE_LINES) lines.removeFirst();
            console.setText(join(lines, "\n") + "\n");
        } else {
            console.append(added);
        }
        if (atEnd) {
            scroll.post(new Runnable() {
                @Override
                public void run() {
                    scroll.scrollTo(0, console.getBottom());
                }
            });
        }
    }

    /** A line of the app's own in the console, and with the time in files/logs/app.log, where adb may read it. */
    private void say(String text) {
        final List<String> one = new ArrayList<>();
        one.add(text);
        show(one, "app");
        files.logs.mkdirs();
        AppFiles.write(new File(files.logs, "app.log"),
                       new java.text.SimpleDateFormat("HH:mm:ss", java.util.Locale.ROOT).format(new java.util.Date()) +
                           " " + text + "\n",
                       true);
    }

    /** The new lines of a log since the last read; a line counts once its newline is there. */
    private static final class Tail {
        private long offset;
        private final ByteArrayOutputStream partial = new ByteArrayOutputStream();

        void reset() {
            offset = 0;
            partial.reset();
        }

        List<String> read(File file) {
            final List<String> out = new ArrayList<>();
            final long length = file.length();
            if (length < offset) reset();  // the log was started afresh
            if (length == offset) return out;
            try (RandomAccessFile f = new RandomAccessFile(file, "r")) {
                f.seek(offset);
                final byte[] bytes = new byte[(int) Math.min(length - offset, 1 << 20)];
                f.readFully(bytes);
                offset += bytes.length;
                int from = 0;
                for (int i = 0; i < bytes.length; ++i) {
                    if (bytes[i] == '\n') {  // never inside a UTF-8 sequence, so lines split on bytes stay whole
                        partial.write(bytes, from, i - from);
                        out.add(new String(partial.toByteArray(), StandardCharsets.UTF_8));
                        partial.reset();
                        from = i + 1;
                    }
                }
                partial.write(bytes, from, bytes.length - from);
            } catch (IOException e) {
                // read again at the next poll
            }
            return out;
        }
    }

    // ---- small helpers ---------------------------------------------------------------------------------------------

    private LinearLayout row() {
        LinearLayout r = new LinearLayout(this);
        r.setOrientation(LinearLayout.HORIZONTAL);
        r.setGravity(Gravity.CENTER_VERTICAL);
        return r;
    }

    private TextView label(String text) {
        TextView t = new TextView(this);
        t.setText(text);
        t.setPadding(0, 0, dp(8), 0);
        return t;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    /**
     * The system window insets, left, top, right and bottom, as API 28 and 29 give them. Those versions have only these
     * calls, which Android deprecated in API 30 for getInsets with WindowInsets.Type; the inset listener uses that from
     * API 30 on (framework_plan.md, Section 159.31).
     */
    @SuppressWarnings("deprecation")
    private static int[] systemWindowInsets(WindowInsets insets) {
        return new int[] {insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                          insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom()};
    }

    private static String join(Iterable<String> parts, String between) {
        final StringBuilder b = new StringBuilder();
        for (String s : parts) {
            if (b.length() > 0) b.append(between);
            b.append(s);
        }
        return b.toString();
    }
}

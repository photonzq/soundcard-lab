package scm.app;

import android.Manifest;
import android.app.ActionBar;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.content.res.TypedArray;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.text.Editable;
import android.text.InputType;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.TextWatcher;
import android.text.style.ForegroundColorSpan;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageButton;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

import io.nayuki.qrcodegen.QrCode;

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
 * The app's one activity (framework_plan.md, Sections 159.7, 159.17 and 159.23; its screen as
 * notes/framework/android_main_screen.md proposes it, in the device's own theme, the user's choice): from the top, the
 * address at which a computer on the same network opens the pages, in large type once the gateway listens, where a tap
 * selects a line and a long press copies it; Copy URL and QR code for the selected address; the three programs' states;
 * Start and Stop; the network and the port, chosen before Start and shown locked while the programs run; the switches
 * for the screen and IPv6; and the console, with the programs' lines as they come, which can take the whole screen. The
 * programs run in the services' own processes, so the activity may close and open again without stopping them.
 */
public final class MainActivity extends Activity {
    private static final int PERMISSION_REQUEST = 1;
    /** How often the activity reads the programs' logs and states: often enough that a line shows at once. */
    private static final long POLL_MS = 250;
    /** The console's length: the newest 2000 lines, the rest stays in the logs until the next Start. */
    private static final int CONSOLE_LINES = 2000;
    /** The lowest port that Linux lets a program without privileges listen on (ip_unprivileged_port_start). */
    private static final int LOWEST_PORT = 1024;
    /** How long after Start the engine counts as starting while its state does not say running yet. */
    private static final long STARTING_MS = 15000;
    /**
     * The colours that mark a program's state, and only that (android_main_screen.md, "Layout and behaviour", the
     * user's choice of the native theme), taken from the pages' own dark theme, made for dark backgrounds, as the user
     * chose once the project palette's muted green and red proved too dim there: its --ok for running or listening and
     * its --error for a recording (frontend/web/style.css, :root[data-theme="dark"]). The outline of any other state
     * is in the screen's second grey (grey).
     */
    private static final int STATE_ACTIVE = 0xFF6CCB5F;
    private static final int STATE_RECORDING = 0xFFFF99A4;
    /**
     * The screen's three greys, the user's choice of no more than three: the theme's own text colours, primary for what
     * is read, secondary for what labels, tertiary for what is inactive or only structure (grey).
     */
    private static final int GREY_READ = 0;
    private static final int GREY_LABEL = 1;
    private static final int GREY_FAINT = 2;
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
    /**
     * The gateway's lines when a page connects or goes, "page connected (N open)" and "page disconnected (N open)"
     * (gw_page_opened and gw_page_closed in gateway/src/gw_core.cpp; interfaces.md, Section 27.6), each with the number
     * of pages open, the pages of the REST interface not counted: the newest line gives the count.
     */
    private static final Pattern PAGES_OPEN = Pattern.compile("\\bpage (?:connected|disconnected) \\((\\d+) open\\)");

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
    /** Everything above the console's header, which the console's Expand hides, in a scroll view of its own. */
    private LinearLayout controls;
    private ScrollView controlsScroll;
    private Spinner network;
    private Switch ipv6;
    /** The key of the network choice the IPv6 switch was last set for; null before the first (followIpv6). */
    private String ipv6SetFor;
    private EditText port;
    /** The network and the port: the fields while stopped, the locked summary while the programs run. */
    private LinearLayout bindingFields;
    private LinearLayout bindingLocked;
    private TextView lockedNetwork;
    private TextView lockedPort;
    private Button start;
    private Button stop;
    private Button copyUrl;
    private Button qrCode;
    private TextView address;
    /** The pages' addresses in large type, one line each, or "- Not running -" (the user's choice). */
    private LinearLayout bigAddress;
    /** What bigAddress shows, so that it is built again only when that changes; null before the first. */
    private String bigShown;
    /** The link that Copy URL and QR code share: the selected line of bigAddress, or null. */
    private String selectedLink;
    private TextView engineState;
    private TextView gatewayState;
    private TextView recorderState;
    private TextView console;
    private ScrollView scroll;
    private ImageButton expand;
    private boolean expanded;
    private boolean polling;
    private boolean gatewayRunning;
    /** Set when Stop is pressed, so that sharing stops at once; cleared once neither program runs. */
    private boolean stopping;
    /** When Start was pressed (SystemClock.uptimeMillis), 0 before; the engine counts as starting for STARTING_MS. */
    private long startedAt;
    private String pendingHost;
    private int pendingPort;
    private boolean pendingIpv6;
    private String announced = "";  // the name the gateway's announcement went out under, or empty
    /** The pages open, as the gateway's newest page line gave it, for this gateway run; 0 before any. */
    private int pagesOpen;
    /** The line under the gateway's state with the pages open, while the gateway runs (the user's suggestion). */
    private TextView gatewayPages;
    /** The QR code's dialog while it is open, and the link it encodes. */
    private AlertDialog qrDialog;
    private String qrLink;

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
        showTitleIcon();
        final int side = dp(16);  // 16 dp side margins (android_main_screen.md, "Layout and behaviour")
        final int pad = dp(8);
        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(side, pad, side, pad);

        controls = new LinearLayout(this);
        controls.setOrientation(LinearLayout.VERTICAL);
        // scrollable, so that no control is out of reach where the screen is short, in landscape or with large text
        controlsScroll = new ScrollView(this);
        controlsScroll.addView(controls, matchWidth());
        root.addView(controlsScroll, matchWidth());

        // The address first: the most legible line of the screen, its place kept while stopped.
        final TextView heading = smallLabel("WEB INTERFACE");
        heading.setGravity(Gravity.CENTER);
        heading.setLetterSpacing(0.08f);
        controls.addView(heading, matchWidth());
        bigAddress = new LinearLayout(this);
        bigAddress.setOrientation(LinearLayout.VERTICAL);
        controls.addView(bigAddress, matchWidth());
        address = new TextView(this);
        address.setGravity(Gravity.CENTER);
        address.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        address.setTextColor(grey(GREY_LABEL));
        address.setTextIsSelectable(true);
        controls.addView(address, matchWidth());

        LinearLayout row = row();
        copyUrl = new Button(this);
        copyUrl.setText("Copy URL");
        qrCode = new Button(this);
        qrCode.setText("QR code");
        row.addView(copyUrl, weighted());
        row.addView(qrCode, weighted());
        controls.addView(row, spaced(dp(6)));
        controls.addView(divider(), dividerParams());

        // The three programs' states, a word beside each mark so that the state reads without its colour.
        row = row();
        row.setGravity(Gravity.TOP);  // the columns aligned at the top, so the gateway's extra line moves no other
        engineState = stateCell(row, "Engine");
        gatewayState = stateCell(row, "Gateway");
        recorderState = stateCell(row, "Recorder");
        // a line's room kept, so that nothing moves when the count comes; read, so in the state word's grey
        gatewayPages = new TextView(this);
        gatewayPages.setText(" ");
        gatewayPages.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        gatewayPages.setTextColor(grey(GREY_READ));
        ((LinearLayout) gatewayState.getParent()).addView(gatewayPages);
        controls.addView(row, spaced(dp(4)));

        row = row();
        start = new Button(this);
        start.setText("Start");
        stop = new Button(this);
        stop.setText("Stop");
        row.addView(start, new LinearLayout.LayoutParams(0, dp(48), 1f));  // equal width, 48 dp high
        row.addView(stop, new LinearLayout.LayoutParams(0, dp(48), 1f));
        controls.addView(row, spaced(dp(8)));
        controls.addView(divider(), dividerParams());

        // The network and the port: the fields while stopped, a locked summary in the same room while running.
        final FrameLayout binding = new FrameLayout(this);
        bindingFields = row();
        final LinearLayout networkColumn = column();
        networkColumn.addView(smallLabel("Network"));
        network = new Spinner(this);
        networkColumn.addView(network, matchWidth());
        bindingFields.addView(networkColumn, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        final LinearLayout portColumn = column();
        portColumn.setPadding(dp(12), 0, 0, 0);
        portColumn.addView(smallLabel("Port"));
        port = new EditText(this);
        port.setInputType(InputType.TYPE_CLASS_NUMBER);
        port.setEms(5);
        port.setSingleLine(true);
        portColumn.addView(port);
        bindingFields.addView(portColumn);
        binding.addView(bindingFields, matchWidth());
        bindingLocked = row();
        final LinearLayout lockedNetworkColumn = column();
        lockedNetworkColumn.addView(smallLabel("Network"));
        lockedNetwork = new TextView(this);
        lockedNetwork.setMaxLines(1);
        lockedNetworkColumn.addView(lockedNetwork);
        bindingLocked.addView(lockedNetworkColumn,
                              new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        final LinearLayout lockedPortColumn = column();
        lockedPortColumn.setPadding(dp(12), 0, 0, 0);
        lockedPortColumn.addView(smallLabel("Port"));
        lockedPort = new TextView(this);
        lockedPortColumn.addView(lockedPort);
        bindingLocked.addView(lockedPortColumn);
        final ImageButton lock = new ImageButton(this);
        lock.setImageResource(android.R.drawable.ic_lock_lock);
        lock.setImageTintList(grey(GREY_LABEL));  // grey, the user's choice
        lock.setBackground(null);
        lock.setContentDescription("Locked while the engine runs");
        lock.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                // the user's request: the lock says how to change the network or the port
                Toast.makeText(MainActivity.this, "To change the network or the port, stop the engine and start it "
                               + "again.", Toast.LENGTH_LONG).show();
            }
        });
        bindingLocked.addView(lock, new LinearLayout.LayoutParams(dp(48), dp(48)));
        bindingLocked.setVisibility(View.INVISIBLE);
        binding.addView(bindingLocked, matchWidth());
        controls.addView(binding, spaced(dp(4)));

        row = row();
        final Switch screen = new Switch(this);
        screen.setText("Keep screen on");
        ipv6 = new Switch(this);
        ipv6.setText("IPv6");  // for every network and this phone only, as the gateway's --ipv6 takes it
        row.addView(screen, weighted());
        final LinearLayout.LayoutParams ipv6Params = weighted();
        ipv6Params.setMarginStart(dp(24));
        row.addView(ipv6, ipv6Params);
        controls.addView(row, spaced(dp(4)));
        controls.addView(divider(), dividerParams());

        // The console: a header with the Expand icon (the user's choice), then the remaining height.
        row = row();
        final TextView consoleLabel = smallLabel("Console");
        row.addView(consoleLabel, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        expand = new ImageButton(this);
        expand.setImageTintList(grey(GREY_LABEL));  // grey, as the lock
        expand.setBackground(null);
        expand.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        expand.setPadding(dp(6), dp(3), dp(6), dp(3));
        expand.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                setExpanded(!expanded);
            }
        });
        // a 48 dp wide touch target across the header's 30 dp (android_main_screen.md, "Layout and behaviour")
        row.addView(expand, new LinearLayout.LayoutParams(dp(48), dp(30)));
        root.addView(row, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(30)));

        scroll = new ScrollView(this);
        console = new TextView(this);
        console.setTypeface(Typeface.MONOSPACE);
        console.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        console.setTextColor(grey(GREY_READ));
        console.setTextIsSelectable(true);
        scroll.addView(console);
        root.addView(scroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        setExpanded(false);  // the icon and its description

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
                v.setPadding(side + left, pad + top, side + right, pad + bottom);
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
                final int p = portTyped();
                // the allowed range by the field, in Android's own error mark
                port.setError(p < LOWEST_PORT || p > 65535 ? "A port from " + LOWEST_PORT + " to 65535" : null);
                showAddress();
            }
        });
        network.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override
            public void onItemSelected(AdapterView<?> parent, View view, int position, long id) {
                followIpv6(selected());
                showAddress();
            }

            @Override
            public void onNothingSelected(AdapterView<?> parent) {}
        });
        ipv6.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton button, boolean on) {
                // kept only where the choice takes IPv6: the switch turned off for one interface is not the user's
                if (ipv6Allowed(selected())) settings.edit().putBoolean("ipv6", on).apply();
                showAddress();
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
                stopping = true;  // sharing stops at once, before the gateway has ended (android_main_screen.md)
                startedAt = 0;
                showAddress();
                startService(new Intent(MainActivity.this, EngineService.class).setAction(EngineService.ACTION_STOP));
            }
        });
        copyUrl.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (selectedLink != null) copy(selectedLink);
            }
        });
        qrCode.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (selectedLink != null && !isLoopback(selectedLink)) showQr(selectedLink);
            }
        });
        showAddress();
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

    @Override
    protected void onDestroy() {
        if (qrDialog != null) qrDialog.dismiss();
        super.onDestroy();
    }

    /**
     * The app's icon beside its title in Android's own title bar, the one title bar (android_main_screen.md); the
     * resource by its name, since the build makes no R class.
     */
    private void showTitleIcon() {
        final ActionBar bar = getActionBar();
        final int icon = getResources().getIdentifier("ic_launcher", "mipmap", getPackageName());
        if (bar == null || icon == 0) return;
        bar.setDisplayShowHomeEnabled(true);
        bar.setIcon(icon);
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
     * Sets the IPv6 switch for the network choice, as the user asked: greyed and off where the choice cannot take IPv6
     * (one interface's IPv4 address), enabled and on, the default, where it can (every network, this phone only). It is
     * set only when the choice changes, so that the user's choice stands while the network's does; for the first
     * choice shown, the saved value counts, on where none is saved.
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
        // Start goes on with the microphone, whatever the answer about the notifications. A refusal: Android stops
        // showing the question after two refusals and answers at once (Section 159.57), so the line says what is true
        // either way and names the one place where the microphone can then be allowed.
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) startPrograms();
        else say("The engine needs the microphone. Press Start to be asked again; if Android shows no question (it "
                 + "stops asking after two refusals), allow the microphone in Android's settings for this app: Apps, "
                 + "Soundcard Lab Engine, Permissions, Microphone.");
    }

    private void startPrograms() {
        pageAddresses.clear();
        everyNetwork = false;
        announced = "";
        pagesOpen = 0;
        stopping = false;
        startedAt = SystemClock.uptimeMillis();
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
            pagesOpen = 0;
        }
        show(engineLog.read(files.log("engine")), "engine");
        show(gatewayLog.read(files.log("gateway")), "gateway");
        final boolean running = engine.running || gateway.running;
        if (!running) stopping = false;  // both have ended: the Stop is done
        if (engine.running || SystemClock.uptimeMillis() - startedAt > STARTING_MS) startedAt = 0;
        start.setEnabled(!running);
        stop.setEnabled(running);
        network.setEnabled(!running);
        ipv6.setEnabled(!running && ipv6Allowed(selected()));
        port.setEnabled(!running);
        // the fields while stopped, the locked summary in the same room while running: nothing below moves
        bindingFields.setVisibility(running ? View.INVISIBLE : View.VISIBLE);
        bindingLocked.setVisibility(running ? View.VISIBLE : View.INVISIBLE);
        gatewayRunning = gateway.running;
        final List<String> shown = gatewayRunning && !stopping ? pagesShown() : Collections.<String>emptyList();
        showStates(engine, gateway, !shown.isEmpty());
        if (running) {
            final Choice c = selected();
            lockedNetwork.setText(c != null ? c.label : "");
            lockedPort.setText(portInUse());
        }
        showAddress();
    }

    /**
     * The three programs' states, each a word with its mark (android_main_screen.md, "State transitions"): the engine
     * starting from Start until its state says running, then running; the gateway listening only once it has given the
     * pages' address for this run, starting before, and ended where it has returned while the engine runs; the
     * recorder ready, starting, recording, or idle while the engine does not run.
     */
    private void showStates(State engine, State gateway, boolean listening) {
        if (engine.running) setState(engineState, stopping ? "Stopping" : "Running", stopping ? 0 : STATE_ACTIVE);
        else setState(engineState, startedAt != 0 ? "Starting" : "Stopped", 0);
        if (gateway.running) {
            if (stopping) setState(gatewayState, "Stopping", 0);
            else if (listening) setState(gatewayState, "Listening", STATE_ACTIVE);
            else setState(gatewayState, "Starting", 0);
        } else if (engine.running && gateway.text.startsWith("ended")) {
            setState(gatewayState, "Ended", 0);  // a failed gateway, told apart while the engine still runs
        } else {
            setState(gatewayState, engine.running || startedAt != 0 ? "Starting" : "Stopped", 0);
        }
        gatewayPages.setText(!gateway.running ? " "
                             : pagesOpen == 0 ? "no page open"
                             : pagesOpen == 1 ? "1 page open" : pagesOpen + " pages open");
        final String r = recorderText(engine.running);
        if (r.equals("recording")) setState(recorderState, "Recording", STATE_RECORDING);
        else if (r.equals("ready")) setState(recorderState, "Ready", 0);
        else if (r.equals("starting")) setState(recorderState, "Starting", 0);
        else setState(recorderState, "Idle", 0);
    }

    /** A state's word after its mark: a filled dot in the given colour, or with 0 an outline in the labels' grey. */
    private void setState(TextView v, String word, int colour) {
        final SpannableStringBuilder s = new SpannableStringBuilder(colour != 0 ? "\u25CF " : "\u25CB ");
        s.setSpan(new ForegroundColorSpan(colour != 0 ? colour : grey(GREY_LABEL).getDefaultColor()), 0, 1,
                  Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        s.append(word);
        v.setText(s);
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

    /** The port the gateway listens on, from its own link (it may have taken the next one), else the one asked for. */
    private String portInUse() {
        for (String link : pageAddresses) {
            final String hostPort = link.replaceFirst("^https?://", "").replaceFirst("/.*$", "");
            final int colon = hostPort.lastIndexOf(':');
            if (colon > 0) return hostPort.substring(colon + 1);
        }
        return Integer.toString(settings.getInt("port", GatewayService.DEFAULT_PORT));
    }

    /**
     * The pages' address: in the large block from the gateway's own lines while it listens and no Stop is under way,
     * with the line below keeping only the name announced by mDNS-SD (the user's choice); else on that line what the
     * chosen network and port will give. Copy URL and QR code act on the selected line, and only while it is shown;
     * QR code is hidden for an address of this phone alone, which no other device can open.
     */
    private void showAddress() {
        final List<String> shown = gatewayRunning && !stopping ? pagesShown() : Collections.<String>emptyList();
        if (selectedLink == null || !shown.contains(selectedLink)) selectedLink = firstShared(shown);
        showBigAddress(shown);
        copyUrl.setEnabled(selectedLink != null);
        qrCode.setEnabled(selectedLink != null);
        qrCode.setVisibility(selectedLink != null && isLoopback(selectedLink) ? View.INVISIBLE : View.VISIBLE);
        if (qrDialog != null && qrDialog.isShowing() && !qrLink.equals(selectedLink)) qrDialog.dismiss();
        if (!shown.isEmpty()) {
            address.setText(announced.isEmpty() ? "" : "Announced by mDNS-SD as \"" + announced + "\"");
            return;
        }
        if (stopping) {
            address.setText("");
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
                if (n.key.startsWith("if:")) all.add(n.host + ":" + p);
            }
            address.setText("Once started: " + join(all, "   ") + (ipv6Taken(c) ? ", and on IPv6" : ""));
        } else if (c.key.equals("local")) {
            address.setText("Once started: 127.0.0.1:" + p + (ipv6Taken(c) ? " or [::1]:" + p : "")
                            + " (on this phone only)");
        } else {
            address.setText("Once started: " + c.host + ":" + p);
        }
    }

    /** The link selected by default: the first that another device can open, else the first. */
    private static String firstShared(List<String> links) {
        for (String link : links) {
            if (!isLoopback(link)) return link;
        }
        return links.isEmpty() ? null : links.get(0);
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
     * the link's scheme; "- Not running -", or "- Stopping -" once Stop is pressed, otherwise, so that the block keeps
     * its place (the user's choices). A tap on a line selects it for Copy URL and QR code, the others then shown
     * fainter; a long press copies its whole link and says so.
     */
    private void showBigAddress(List<String> links) {
        final String key = (stopping ? "stopping\n" : "") + join(links, "\n") + "\n" + selectedLink;
        if (key.equals(bigShown)) return;
        bigShown = key;
        bigAddress.removeAllViews();
        if (links.isEmpty()) {
            final TextView t = bigLine(stopping ? "- Stopping -" : "- Not running -");
            t.setTextColor(grey(GREY_FAINT));  // inactive
            bigAddress.addView(t, bigLineParams());
            return;
        }
        for (final String link : links) {
            final TextView t = bigLine(shownAddress(link));
            if (links.size() > 1 && !link.equals(selectedLink)) t.setTextColor(grey(GREY_FAINT));  // not selected
            t.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    selectedLink = link;
                    showAddress();
                }
            });
            t.setOnLongClickListener(new View.OnLongClickListener() {
                @Override
                public boolean onLongClick(View v) {
                    copy(link);
                    return true;
                }
            });
            bigAddress.addView(t, bigLineParams());
        }
    }

    /**
     * A link as the large block shows it: the host and the port, without the scheme and the closing slash. Within an
     * IPv6 address a zero-width space follows each colon, and one stands before the port's colon, so that a long
     * address wraps between its groups, and never within the port, once the type has reached its smallest size.
     */
    private static String shownAddress(String link) {
        final String hostPort = link.replaceFirst("^https?://", "").replaceFirst("/$", "");
        if (!hostPort.startsWith("[")) return hostPort;
        final int close = hostPort.indexOf(']');
        if (close < 0) return hostPort;
        return hostPort.substring(0, close).replace(":", ":\u200B") + "]\u200B" + hostPort.substring(close + 1);
    }

    /** Copies a link of the pages whole, with its scheme and closing slash, and says so. */
    private void copy(String link) {
        final ClipboardManager clipboard = getSystemService(ClipboardManager.class);
        if (clipboard != null) clipboard.setPrimaryClip(ClipData.newPlainText("Pages", link));
        Toast.makeText(this, "Address copied", Toast.LENGTH_SHORT).show();
    }

    /**
     * A line of the large block: bold and centred, as large as its room allows from 34 sp down to 14 sp (TextView's
     * uniform autosizing, API 26), on one line, or on two for a long IPv6 address at the smallest size.
     */
    private TextView bigLine(String text) {
        final TextView t = new TextView(this);
        t.setText(text);
        t.setTextColor(Color.WHITE);  // the user's choice, on the dark Theme.DeviceDefault
        t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setGravity(Gravity.CENTER);
        t.setMaxLines(2);
        t.setAutoSizeTextTypeUniformWithConfiguration(14, 34, 1, TypedValue.COMPLEX_UNIT_SP);
        return t;
    }

    /** A large line's room: the whole width and a fixed height, which autosizing needs to fit the text into. */
    private LinearLayout.LayoutParams bigLineParams() {
        return new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(52));
    }

    // ---- the QR code -------------------------------------------------------------------------------------------------

    /**
     * The QR code of a link in a dialog, made on the phone with Project Nayuki's encoder
     * (android/third_party/qrcodegen; android_main_screen.md, "Sharing a URL"): the whole link, error correction level
     * M, black modules on an opaque white square with the four-module quiet zone on every side, each module a whole
     * number of pixels, floor(W / (N + 8)) for N modules in W pixels, drawn without scaling or smoothing; the link in
     * full beneath it. The dialog closes when the selected link changes or sharing stops.
     */
    private void showQr(String link) {
        final QrCode qr;
        try {
            qr = QrCode.encodeText(link, QrCode.Ecc.MEDIUM);
        } catch (RuntimeException e) {  // DataTooLongException: a link too long for any QR version
            Toast.makeText(this, "This address is too long for a QR code.", Toast.LENGTH_LONG).show();
            return;
        }
        final int quiet = 4;
        final int modules = qr.size + 2 * quiet;
        // 70 % of the screen's shorter side, which leaves the dialog's own margins and padding room on a phone
        final int room = Math.round(0.7f * Math.min(getResources().getDisplayMetrics().widthPixels,
                                                    getResources().getDisplayMetrics().heightPixels));
        final int unit = Math.max(1, room / modules);
        final int side = unit * modules;
        final int[] pixels = new int[side * side];
        for (int y = 0; y < side; ++y) {
            final int my = y / unit - quiet;
            for (int x = 0; x < side; ++x) {
                final int mx = x / unit - quiet;
                final boolean dark = mx >= 0 && my >= 0 && mx < qr.size && my < qr.size && qr.getModule(mx, my);
                pixels[y * side + x] = dark ? Color.BLACK : Color.WHITE;
            }
        }
        final Bitmap bitmap = Bitmap.createBitmap(pixels, side, side, Bitmap.Config.ARGB_8888);
        final LinearLayout box = column();
        box.setGravity(Gravity.CENTER_HORIZONTAL);
        box.setPadding(dp(16), dp(16), dp(16), dp(8));
        final ImageView image = new ImageView(this);
        image.setImageBitmap(bitmap);
        image.setScaleType(ImageView.ScaleType.CENTER);  // drawn at its own size: no rescaling of the modules
        box.addView(image, new LinearLayout.LayoutParams(side, side));
        final TextView url = new TextView(this);
        url.setText(link);
        url.setGravity(Gravity.CENTER);
        url.setTextIsSelectable(true);
        url.setPadding(0, dp(12), 0, 0);
        box.addView(url, matchWidth());
        if (qrDialog != null) qrDialog.dismiss();
        qrLink = link;
        qrDialog = new AlertDialog.Builder(this).setView(box).setPositiveButton("Close", null).create();
        qrDialog.show();
    }

    // ---- the console ------------------------------------------------------------------------------------------------

    /** The console over the whole screen below the title, or back below the controls; its lines and place stay. */
    private void setExpanded(boolean on) {
        expanded = on;
        controlsScroll.setVisibility(on ? View.GONE : View.VISIBLE);
        // four corner marks pointing outward to expand, inward to collapse (android/res/drawable); the resource by
        // its name, since the build makes no R class
        final int icon = getResources().getIdentifier(on ? "ic_console_collapse" : "ic_console_expand", "drawable",
                                                      getPackageName());
        if (icon != 0) expand.setImageResource(icon);
        expand.setContentDescription(on ? "Collapse the console" : "Expand the console");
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
                final Matcher o = PAGES_OPEN.matcher(line);
                if (o.find()) pagesOpen = Integer.parseInt(o.group(1));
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

    private LinearLayout column() {
        LinearLayout c = new LinearLayout(this);
        c.setOrientation(LinearLayout.VERTICAL);
        return c;
    }

    /** A small label, 12 sp in the labels' grey. */
    private TextView smallLabel(String text) {
        final TextView t = new TextView(this);
        t.setText(text);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        t.setTextColor(grey(GREY_LABEL));
        return t;
    }

    /** One of the three states' columns: the program's name above its state, centred; returns the state's view. */
    private TextView stateCell(LinearLayout row, String name) {
        final LinearLayout cell = column();
        cell.setGravity(Gravity.CENTER_HORIZONTAL);
        final TextView label = smallLabel(name);
        cell.addView(label);
        final TextView value = new TextView(this);
        value.setTypeface(Typeface.DEFAULT_BOLD);
        value.setTextColor(grey(GREY_READ));
        cell.addView(value);
        row.addView(cell, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        return value;
    }

    /**
     * One of the screen's three greys (GREY_READ, GREY_LABEL, GREY_FAINT): the theme's own textColorPrimary,
     * textColorSecondary or textColorTertiary, so that every text, icon and line of the app's own takes one of three
     * levels (the user's choice); the buttons, fields and switches keep the theme's own drawing.
     */
    private ColorStateList grey(int level) {
        final int[] attrs = {android.R.attr.textColorPrimary, android.R.attr.textColorSecondary,
                             android.R.attr.textColorTertiary};
        final TypedArray a = getTheme().obtainStyledAttributes(new int[] {attrs[level]});
        try {
            final ColorStateList c = a.getColorStateList(0);
            return c != null ? c : ColorStateList.valueOf(Color.GRAY);
        } finally {
            a.recycle();
        }
    }

    /** A thin divider between the groups, in the faint grey, the third of the screen's three. */
    private View divider() {
        final View d = new View(this);
        d.setBackgroundColor(grey(GREY_FAINT).getDefaultColor());
        return d;
    }

    /** A divider's room: the whole width, 1 dp high, 10 dp above and below (10 to 14 dp between groups). */
    private LinearLayout.LayoutParams dividerParams() {
        final LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1));
        p.setMargins(0, dp(10), 0, dp(10));
        return p;
    }

    private static LinearLayout.LayoutParams matchWidth() {
        return new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
    }

    private static LinearLayout.LayoutParams weighted() {
        return new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
    }

    /** The whole width, with the given room above. */
    private static LinearLayout.LayoutParams spaced(int above) {
        final LinearLayout.LayoutParams p = matchWidth();
        p.setMargins(0, above, 0, 0);
        return p;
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

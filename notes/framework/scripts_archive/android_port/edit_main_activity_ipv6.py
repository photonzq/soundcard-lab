"""One-off edit, kept in the archive (plan Section 159.37): the activity's tickbox "IPv6 as well", offered for every
network and for this phone only, saved like the port and passed to the engine's service; and the announced name, read
from the gateway's mDNS lines, shown beside the pages' addresses. Writes nothing unless every anchor occurs once. Run
from the repository root."""
import sys
from pathlib import Path

p = Path("android/src/scm/app/MainActivity.java")
t = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in t else "\n"
s = t.replace("\r\n", "\n")
edits = [
("""    private static final Pattern PAGE_ADDRESS = Pattern.compile("\\\\bopen (https?://\\\\S+)");
""", """    private static final Pattern PAGE_ADDRESS = Pattern.compile("\\\\bopen (https?://\\\\S+)");
    /**
     * The gateway's lines with the name announced by mDNS (gateway/src/announce.cpp): 'mDNS: "NAME" is announced on
     * the network', or, after a conflict, '...; announced as "NAME"' (Section 159.37).
     */
    private static final Pattern ANNOUNCED = Pattern.compile("mDNS: \\"(.*)\\" is announced on the network");
    private static final Pattern RENAMED = Pattern.compile("mDNS: .*; announced as \\"(.*)\\"");
"""),
("""    private Spinner network;
""", """    private Spinner network;
    private CheckBox ipv6;
"""),
("""    private int pendingPort;
""", """    private int pendingPort;
    private boolean pendingIpv6;
    private String announced = "";  // the name the gateway's announcement went out under, or empty
"""),
("""        row.addView(network, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        root.addView(row);
""", """        row.addView(network, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        root.addView(row);

        row = row();
        ipv6 = new CheckBox(this);
        ipv6.setText("IPv6 as well");  // for every network and this phone only, as the gateway's --ipv6 takes it
        row.addView(ipv6);
        root.addView(row);
"""),
("""            public void onItemSelected(AdapterView<?> parent, View view, int position, long id) {
                showAddress(gatewayRunning);
            }""", """            public void onItemSelected(AdapterView<?> parent, View view, int position, long id) {
                ipv6.setEnabled(!gatewayRunning && ipv6Allowed(selected()));
                showAddress(gatewayRunning);
            }"""),
("""        screen.setChecked(settings.getBoolean("screen", false));
""", """        ipv6.setChecked(settings.getBoolean("ipv6", false));
        ipv6.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton button, boolean on) {
                settings.edit().putBoolean("ipv6", on).apply();
                showAddress(gatewayRunning);
            }
        });
        screen.setChecked(settings.getBoolean("screen", false));
"""),
("""    /** The port typed, or -1. */""", """    /**
     * Whether IPv6 can be added to the choice: the gateway adds it to every network and to this phone only, and refuses
     * --ipv6 with the IPv4 address of one interface (listen_address.h).
     */
    private static boolean ipv6Allowed(Choice c) {
        return c != null && (c.key.equals("any") || c.key.equals("local"));
    }

    /** IPv6 asked for and possible with the choice. */
    private boolean ipv6Taken(Choice c) {
        return ipv6.isChecked() && ipv6Allowed(c);
    }

    /** The port typed, or -1. */"""),
("""        settings.edit().putInt("port", p).putString("network", c.key).apply();
        pendingHost = host;
        pendingPort = p;
""", """        settings.edit().putInt("port", p).putString("network", c.key).apply();
        pendingHost = host;
        pendingPort = p;
        pendingIpv6 = ipv6Taken(c);
"""),
("""        pageAddresses.clear();
        startForegroundService(new Intent(this, EngineService.class)
                                   .setAction(EngineService.ACTION_START)
                                   .putExtra(EngineService.EXTRA_HOST, pendingHost)
                                   .putExtra(EngineService.EXTRA_PORT, pendingPort));""",
"""        pageAddresses.clear();
        announced = "";
        startForegroundService(new Intent(this, EngineService.class)
                                   .setAction(EngineService.ACTION_START)
                                   .putExtra(EngineService.EXTRA_HOST, pendingHost)
                                   .putExtra(EngineService.EXTRA_PORT, pendingPort)
                                   .putExtra(EngineService.EXTRA_IPV6, pendingIpv6));"""),
("""            gatewayLog.reset();
            pageAddresses.clear();
        }""", """            gatewayLog.reset();
            pageAddresses.clear();
            announced = "";
        }"""),
("""        network.setEnabled(!running);
        port.setEnabled(!running);""", """        network.setEnabled(!running);
        ipv6.setEnabled(!running && ipv6Allowed(selected()));
        port.setEnabled(!running);"""),
("""        if (gatewayRunning && !pageAddresses.isEmpty()) {
            address.setText("Pages: " + join(pageAddresses, "   "));
            return;
        }""", """        if (gatewayRunning && !pageAddresses.isEmpty()) {
            address.setText("Pages: " + join(pageAddresses, "   ")
                            + (announced.isEmpty() ? "" : "   Announced as \\"" + announced + "\\""));
            return;
        }"""),
("""            address.setText("Pages, once started: " + join(all, "   "));
        } else if (c.key.equals("local")) {
            address.setText("Pages, once started: http://127.0.0.1:" + p + "/ (on this phone only)");""",
"""            address.setText("Pages, once started: " + join(all, "   ") + (ipv6Taken(c) ? ", and on IPv6" : ""));
        } else if (c.key.equals("local")) {
            address.setText("Pages, once started: http://127.0.0.1:" + p + "/"
                            + (ipv6Taken(c) ? " or http://[::1]:" + p + "/" : "") + " (on this phone only)");"""),
("""                final Matcher m = PAGE_ADDRESS.matcher(line);
                if (m.find()) pageAddresses.add(m.group(1));""", """                final Matcher m = PAGE_ADDRESS.matcher(line);
                if (m.find()) pageAddresses.add(m.group(1));
                final Matcher a = ANNOUNCED.matcher(line);
                final Matcher r = RENAMED.matcher(line);
                if (a.find()) announced = a.group(1);
                else if (r.find()) announced = r.group(1);"""),
]
for old, new in edits:
    if s.count(old) != 1:
        sys.exit("anchor not found once: " + old[:70])
for old, new in edits:
    s = s.replace(old, new)
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("MainActivity.java edited")

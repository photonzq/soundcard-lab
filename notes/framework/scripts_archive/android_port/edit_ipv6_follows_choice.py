"""The tickbox "IPv6 as well" follows the network choice, as the user asked: unticked whenever it is greyed (one
interface's IPv4 address, which the gateway refuses with --ipv6), and ticked, its new default, when a choice that
takes IPv6 is made (every network, this phone only); its saved value counts only for such a choice. Edits
android/src/scm/app/MainActivity.java and adds a paragraph to plan Section 159.37. Every anchor must occur once, else
nothing is written; line endings kept. Run from the repository's root: python <this script>
"""
import sys
from pathlib import Path

EDITS = {
    "android/src/scm/app/MainActivity.java": [
        ("""    private CheckBox ipv6;
""",
         """    private CheckBox ipv6;
    /** The key of the network choice the IPv6 tickbox was last set for; null before the first (followIpv6). */
    private String ipv6SetFor;
"""),
        ("""            public void onItemSelected(AdapterView<?> parent, View view, int position, long id) {
                ipv6.setEnabled(!gatewayRunning && ipv6Allowed(selected()));
                showAddress(gatewayRunning);""",
         """            public void onItemSelected(AdapterView<?> parent, View view, int position, long id) {
                followIpv6(selected());
                showAddress(gatewayRunning);"""),
        ("""        ipv6.setChecked(settings.getBoolean("ipv6", false));
        ipv6.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton button, boolean on) {
                settings.edit().putBoolean("ipv6", on).apply();
                showAddress(gatewayRunning);
            }
        });""",
         """        ipv6.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton button, boolean on) {
                // kept only where the choice takes IPv6: the tickbox unticked for one interface is not the user's
                if (ipv6Allowed(selected())) settings.edit().putBoolean("ipv6", on).apply();
                showAddress(gatewayRunning);
            }
        });"""),
        ("""    /** IPv6 asked for and possible with the choice. */""",
         """    /**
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

    /** IPv6 asked for and possible with the choice. */"""),
    ],
    "notes/framework/framework_plan.md": [
        ("""Nothing of it has run on the phone: the registration, the name Android reports, the netlink list in the app, and the
tickbox are for the next trial there.
""",
         """Nothing of it has run on the phone: the registration, the name Android reports, the netlink list in the app, and the
tickbox are for the next trial there.

**The tickbox follows the network choice (the user's later choice).** Greyed for one interface's IPv4 address, the
tickbox went on showing the state it held before, ticked or not. The user asked that it show unticked whenever it is
greyed, and that it turn on, now its default, when a choice that takes IPv6 is made. The activity sets it whenever
the network choice changes (`followIpv6`): unticked and greyed for one interface, ticked and enabled for every network
and for this phone only, where the user may still untick it, which then stands until the choice changes. The saved
value is kept only while the choice takes IPv6, and it counts for the first choice shown, ticked where none is saved.
This replaces the default off chosen above.
"""),
    ],
}

out = {}
for path, edits in EDITS.items():
    data = Path(path).read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in data else "\n"
    for old, new in edits:
        o, n = old.replace("\n", nl), new.replace("\n", nl)
        if data.count(o) != 1:
            sys.exit(f"{path}: anchor found {data.count(o)} times, nothing written: {old[:60]!r}")
        data = data.replace(o, n)
    out[path] = data
for path, data in out.items():
    Path(path).write_bytes(data.encode("utf-8"))
    print("written", path)

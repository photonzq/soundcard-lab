"""Plan Section 159.55, claim 7 and the minor claim on rates(): GatewayService's announcedName is volatile, since
NsdManager's callbacks write it on their own thread, and a failed registration clears the listener on the main thread,
so that the next withdrawal does not unregister a listener NsdManager has dropped; SystemReports.rates() gives "any
rate" (an empty field) where one of the device's PCM profiles lists no rate. Every anchor must occur once, else
nothing is written; line endings kept. Run from the repository's root."""
import sys
from pathlib import Path

EDITS = {
    "android/src/scm/app/GatewayService.java": [
        ("""    private String announcedName = "";""",
         """    // written by NsdManager's callbacks on NsdManager's own thread and by register() on the main thread (Section 159.55)
    private volatile String announcedName = "";"""),
        ("""            public void onRegistrationFailed(NsdServiceInfo failed, int error) {
                final String reason = "Android's responder refused the registration (NsdManager error " + error + ")";
                Bridge.gatewayAnnounceOutcome(2, new byte[0], reason.getBytes(StandardCharsets.UTF_8));
            }""",
         """            public void onRegistrationFailed(NsdServiceInfo failed, int error) {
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
            }"""),
    ],
    "android/src/scm/app/SystemReports.java": [
        ("""     * The rates that Android lists for the device, separated by commas: those of its audio profiles for the PCM
     * encodings (API 31), else getSampleRates(); empty where it lists none, which means any rate (Section 159.54).
     */
    private static String rates(AudioDeviceInfo d) {
        final TreeSet<Integer> set = new TreeSet<>();
        if (Build.VERSION.SDK_INT >= 31) {
            for (AudioProfile p : d.getAudioProfiles()) {
                final int f = p.getFormat();
                if (f == AudioFormat.ENCODING_PCM_16BIT || f == AudioFormat.ENCODING_PCM_FLOAT
                    || f == AudioFormat.ENCODING_PCM_24BIT_PACKED || f == AudioFormat.ENCODING_PCM_32BIT)
                    for (int r : p.getSampleRates()) set.add(r);
            }
        }""",
         """     * The rates that Android lists for the device, separated by commas: those of its audio profiles for the PCM
     * encodings (API 31), else getSampleRates(); empty where it lists none, which means any rate (Section 159.54). A
     * PCM profile with no rate listed takes any rate, as getSampleRates() without one does, so the device's field is
     * then empty whatever its other profiles list (Section 159.55).
     */
    private static String rates(AudioDeviceInfo d) {
        final TreeSet<Integer> set = new TreeSet<>();
        if (Build.VERSION.SDK_INT >= 31) {
            for (AudioProfile p : d.getAudioProfiles()) {
                final int f = p.getFormat();
                if (f == AudioFormat.ENCODING_PCM_16BIT || f == AudioFormat.ENCODING_PCM_FLOAT
                    || f == AudioFormat.ENCODING_PCM_24BIT_PACKED || f == AudioFormat.ENCODING_PCM_32BIT) {
                    final int[] listed = p.getSampleRates();
                    if (listed.length == 0) return "";  // any rate
                    for (int r : listed) set.add(r);
                }
            }
        }"""),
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

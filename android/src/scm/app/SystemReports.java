package scm.app;

import android.content.Context;
import android.media.AudioDeviceCallback;
import android.media.AudioDeviceInfo;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioProfile;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

/**
 * What only Java can read on Android, reported into the engine while the engine runs (framework_plan.md, Sections
 * 159.31 and 159.34; interfaces.md, Section 27.7), from a thread of its own in the engine's process, where the engine's
 * library is loaded. Once a second it reports the volume of the media stream, which Android applies to the engine's
 * output: the stream's index over its largest index, whether Android mutes the stream, and the stream's level in dB on
 * the type of the device that the engine's output plays to. At every change of the connected devices it reports the
 * inputs and the outputs that Android lists, of the types an app can record from or play to, which the engine offers
 * in its device list. The effects on the engine's capture are not reported (Section 159.31), so they stay unknown, as
 * from adb's shell.
 */
final class SystemReports {
    /** Once a second, as the engine reads the reports into its stream status (interfaces.md, Section 27.7). */
    private static final long PERIOD_MS = 1000;
    /**
     * Android's floor for a stream's gain: getStreamVolumeDb gives minus infinity for a gain at or below it (AOSP
     * frameworks/base, media/java/android/media/AudioManager.java, VOLUME_MIN_DB = -758.0f, used in getStreamVolumeDb).
     * The report gives the floor in place of minus infinity, since the pages' JSON has no infinity (the gateway writes
     * it as null, json.cpp) and the calibration page reads a level below -120 dB as the slider at 0 (calibration.js).
     */
    private static final double VOLUME_MIN_DB = -758.0;
    /** The stream of the media usage, which the engine's output has (interfaces.md, Section 27.7). */
    private static final int STREAM = AudioManager.STREAM_MUSIC;

    /** The longest product name kept, so that the type's words and a suffix still fit the engine's 127 bytes. */
    private static final int PRODUCT_CHARS = 80;

    private final AudioManager audio;
    private final HandlerThread thread = new HandlerThread("reports");
    private Handler handler;
    /** Devices to report again at the next tick: the last report found no engine yet (its library not yet loaded). */
    private boolean devicesPending;

    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            reportVolume();
            if (devicesPending) reportDevices();
            handler.postDelayed(this, PERIOD_MS);
        }
    };

    /**
     * Android calls it at its registration with every connected device and then at every change (AOSP
     * AudioManager.java, broadcastDeviceListChange_sync; framework_plan.md, Section 159.34): each call reports both
     * lists whole, on the reports' thread.
     */
    private final AudioDeviceCallback devices = new AudioDeviceCallback() {
        @Override
        public void onAudioDevicesAdded(AudioDeviceInfo[] added) {
            reportDevices();
        }

        @Override
        public void onAudioDevicesRemoved(AudioDeviceInfo[] removed) {
            reportDevices();
        }
    };

    SystemReports(Context context) {
        audio = context.getSystemService(AudioManager.class);
    }

    /** Starts the reports; called once, as the engine starts. */
    void start() {
        thread.start();
        handler = new Handler(thread.getLooper());
        handler.post(tick);
        audio.registerAudioDeviceCallback(devices, handler);
    }

    /**
     * Stops the reports, from any thread. A report under way still reaches the engine, which takes it at any time of
     * its run, after its end included (android_reports.cpp).
     */
    void stop() {
        audio.unregisterAudioDeviceCallback(devices);
        thread.quit();
    }

    private void reportVolume() {
        final int id = Bridge.outputDeviceId();
        final AudioDeviceInfo device = id != 0 ? outputDevice(id) : null;
        if (device == null) {  // no output open, or Android lists no output device of that id
            Bridge.reportOutputVolume(id, false, false, 0, 0);
            return;
        }
        final int index = audio.getStreamVolume(STREAM);
        final int max = audio.getStreamMaxVolume(STREAM);
        final boolean mute = audio.isStreamMute(STREAM);
        double db;
        try {
            db = audio.getStreamVolumeDb(STREAM, index, device.getType());
        } catch (IllegalArgumentException e) {
            // A device type that Android gives no volume for, or an index that moved out of range between the calls
            // (getStreamVolumeDb in AudioManager.java checks both): unknown until the next report.
            Bridge.reportOutputVolume(id, false, false, 0, 0);
            return;
        }
        if (Double.isNaN(db)) {
            Bridge.reportOutputVolume(id, false, false, 0, 0);
            return;
        }
        if (db == Double.NEGATIVE_INFINITY) db = VOLUME_MIN_DB;
        Bridge.reportOutputVolume(id, true, mute, db, max > 0 ? (double) index / max : 0);
    }

    /** The output device that Android lists with this id; null if none. */
    private AudioDeviceInfo outputDevice(int id) {
        for (AudioDeviceInfo d : audio.getDevices(AudioManager.GET_DEVICES_OUTPUTS)) {
            if (d.getId() == id) return d;
        }
        return null;
    }

    // ---- the devices (framework_plan.md, Section 159.34) -----------------------------------------------------------

    /**
     * Reports the inputs and the outputs that Android lists, of the types offered, each list whole. Before the engine's
     * library is loaded the calls find nothing, and the lists go out again with the next tick.
     */
    private void reportDevices() {
        final boolean in = Bridge.reportDevices(true, deviceLines(true).getBytes(StandardCharsets.UTF_8));
        final boolean out = Bridge.reportDevices(false, deviceLines(false).getBytes(StandardCharsets.UTF_8));
        devicesPending = !(in && out);
    }

    /**
     * One line per device offered: AAudio's id (AudioDeviceInfo.getId), a tab, the device's name, a tab and the rates
     * that Android lists for the device (rates(); Section 159.54).
     */
    private String deviceLines(boolean capture) {
        final List<AudioDeviceInfo> kept = new ArrayList<>();
        final List<String> names = new ArrayList<>();
        final Map<String, Integer> times = new HashMap<>();
        for (AudioDeviceInfo d : audio.getDevices(capture ? AudioManager.GET_DEVICES_INPUTS
                                                          : AudioManager.GET_DEVICES_OUTPUTS)) {
            final String name = baseName(d, capture);
            if (name == null) continue;
            kept.add(d);
            names.add(name);
            final Integer n = times.get(name);
            times.put(name, n == null ? 1 : n + 1);
        }
        final StringBuilder b = new StringBuilder();
        for (int i = 0; i < kept.size(); ++i) {
            final AudioDeviceInfo d = kept.get(i);
            String name = names.get(i);
            if (times.get(name) > 1) name += " (" + tellApart(d) + ")";  // two devices would read the same
            b.append(d.getId()).append('\t').append(name).append('\t').append(rates(d)).append('\n');
        }
        return b.toString();
    }

    /**
     * The rates that Android lists for the device, separated by commas: those of its audio profiles for the PCM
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
        }
        if (set.isEmpty())
            for (int r : d.getSampleRates()) set.add(r);
        final StringBuilder b = new StringBuilder();
        for (int r : set) {
            if (b.length() > 0) b.append(',');
            b.append(r);
        }
        return b.toString();
    }

    /**
     * The device's name, or null for a type that the engine does not offer (Section 159.34, the user's choices B of D1
     * and A of D3): the type in words, and for a device that is not built in, its product name after a colon.
     */
    private static String baseName(AudioDeviceInfo d, boolean capture) {
        final int type = d.getType();
        final String words = typeWords(type, capture);
        if (words == null || !namedByProduct(type)) return words;
        final String product = clean(d.getProductName());
        return product.isEmpty() ? words : words + ": " + product;
    }

    /**
     * The words for the types that an app can record from (capture) or play to with the media usage; null for the
     * others: the telephony, the earpiece of calls, Bluetooth SCO's output (Android's path for calls), the speaker's
     * "safe" twin, FM and the FM and TV tuners, the remote submix, the bus, IP devices, speaker groups, LE broadcasts
     * and devices of unknown type (AudioDeviceInfo's TYPE_ constants as API 36 has them; Section 159.34, D1).
     */
    private static String typeWords(int type, boolean capture) {
        switch (type) {
            case AudioDeviceInfo.TYPE_BUILTIN_MIC: return capture ? "Built-in microphone" : null;
            case AudioDeviceInfo.TYPE_BUILTIN_SPEAKER: return capture ? null : "Built-in speaker";
            case AudioDeviceInfo.TYPE_WIRED_HEADSET: return "Wired headset";
            case AudioDeviceInfo.TYPE_WIRED_HEADPHONES: return capture ? null : "Wired headphones";
            case AudioDeviceInfo.TYPE_USB_DEVICE: return "USB";
            case AudioDeviceInfo.TYPE_USB_HEADSET: return "USB headset";
            case AudioDeviceInfo.TYPE_USB_ACCESSORY: return "USB accessory";
            case AudioDeviceInfo.TYPE_BLUETOOTH_SCO: return capture ? "Bluetooth headset" : null;
            case AudioDeviceInfo.TYPE_BLUETOOTH_A2DP: return "Bluetooth";
            case AudioDeviceInfo.TYPE_BLE_HEADSET: return "Bluetooth LE headset";
            case AudioDeviceInfo.TYPE_BLE_SPEAKER: return capture ? null : "Bluetooth LE speaker";
            case AudioDeviceInfo.TYPE_HEARING_AID: return capture ? null : "Hearing aid";
            case AudioDeviceInfo.TYPE_LINE_ANALOG: return capture ? "Line in" : "Line out";
            case AudioDeviceInfo.TYPE_LINE_DIGITAL: return capture ? "Digital in" : "Digital out";
            case AudioDeviceInfo.TYPE_AUX_LINE: return capture ? "Aux in" : "Aux out";
            case AudioDeviceInfo.TYPE_DOCK: return "Dock";
            case AudioDeviceInfo.TYPE_DOCK_ANALOG: return "Dock, analog";
            case AudioDeviceInfo.TYPE_HDMI: return "HDMI";
            case AudioDeviceInfo.TYPE_HDMI_ARC: return "HDMI ARC";
            case AudioDeviceInfo.TYPE_HDMI_EARC: return "HDMI eARC";
            default: return null;
        }
    }

    /** Whether the product name follows the type's words: for USB, Bluetooth, hearing aids and HDMI. */
    private static boolean namedByProduct(int type) {
        switch (type) {
            case AudioDeviceInfo.TYPE_USB_DEVICE:
            case AudioDeviceInfo.TYPE_USB_HEADSET:
            case AudioDeviceInfo.TYPE_USB_ACCESSORY:
            case AudioDeviceInfo.TYPE_BLUETOOTH_SCO:
            case AudioDeviceInfo.TYPE_BLUETOOTH_A2DP:
            case AudioDeviceInfo.TYPE_BLE_HEADSET:
            case AudioDeviceInfo.TYPE_BLE_SPEAKER:
            case AudioDeviceInfo.TYPE_HEARING_AID:
            case AudioDeviceInfo.TYPE_HDMI:
            case AudioDeviceInfo.TYPE_HDMI_ARC:
            case AudioDeviceInfo.TYPE_HDMI_EARC:
                return true;
            default:
                return false;
        }
    }

    /**
     * What tells apart two devices that would read the same: a built-in device's address (as a microphone's place on
     * the phone, where Android gives one), else AAudio's id. A Bluetooth device's address, its hardware address, is
     * never shown.
     */
    private static String tellApart(AudioDeviceInfo d) {
        final int type = d.getType();
        if (type == AudioDeviceInfo.TYPE_BUILTIN_MIC || type == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER) {
            final String address = clean(d.getAddress());
            if (!address.isEmpty()) return address;
        }
        return "id " + d.getId();
    }

    /**
     * A name as one line, without the report's tab and newline, at most PRODUCT_CHARS characters, cut between two
     * characters, never inside a surrogate pair, which UTF-8 would write as "?".
     */
    private static String clean(CharSequence s) {
        if (s == null) return "";
        final String t = s.toString().replaceAll("[\\t\\r\\n]+", " ").trim();
        if (t.length() <= PRODUCT_CHARS) return t;
        final int cut = Character.isHighSurrogate(t.charAt(PRODUCT_CHARS - 1)) ? PRODUCT_CHARS - 1 : PRODUCT_CHARS;
        return t.substring(0, cut);
    }
}

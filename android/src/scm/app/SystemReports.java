package scm.app;

import android.content.Context;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;
import android.os.Handler;
import android.os.HandlerThread;

/**
 * What only Java can read on Android, reported into the engine once a second while the engine runs (framework_plan.md,
 * Section 159.31; interfaces.md, Section 27.7), from a thread of its own in the engine's process, where the engine's
 * library is loaded. It reports the volume of the media stream, which Android applies to the engine's output: the
 * stream's index over its largest index, whether Android mutes the stream, and the stream's level in dB on the type of
 * the device that the engine's output plays to. The effects on the engine's capture are not reported (Section 159.31),
 * so they stay unknown, as from adb's shell.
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

    private final AudioManager audio;
    private final HandlerThread thread = new HandlerThread("reports");
    private Handler handler;

    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            reportVolume();
            handler.postDelayed(this, PERIOD_MS);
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
    }

    /**
     * Stops the reports, from any thread. A report under way still reaches the engine, which takes it at any time of
     * its run, after its end included (android_reports.cpp).
     */
    void stop() {
        thread.quit();
    }

    private void reportVolume() {
        final int id = Bridge.outputDeviceId();
        final AudioDeviceInfo device = id != 0 ? outputDevice(id) : null;
        if (device == null) {  // no output open, or Android lists no output device of that id
            Bridge.reportOutputVolume(false, false, 0, 0);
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
            Bridge.reportOutputVolume(false, false, 0, 0);
            return;
        }
        if (Double.isNaN(db)) {
            Bridge.reportOutputVolume(false, false, 0, 0);
            return;
        }
        if (db == Double.NEGATIVE_INFINITY) db = VOLUME_MIN_DB;
        Bridge.reportOutputVolume(true, mute, db, max > 0 ? (double) index / max : 0);
    }

    /** The output device that Android lists with this id; null if none. */
    private AudioDeviceInfo outputDevice(int id) {
        for (AudioDeviceInfo d : audio.getDevices(AudioManager.GET_DEVICES_OUTPUTS)) {
            if (d.getId() == id) return d;
        }
        return null;
    }
}

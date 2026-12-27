package scm.app;

/**
 * The calls into the programs, through libscmbridge.so (android/jni/scm_bridge.cpp; framework_plan.md, Section 159.23).
 */
final class Bridge {
    static {
        System.loadLibrary("scmbridge");
    }

    private Bridge() {}

    /**
     * Runs a program's entry function on the calling thread, with its standard output and error appended to logPath and
     * the NAME=value pairs of environment set in this process first. Returns the program's exit status, or 127 when the
     * library or the function is missing (the reason is then in the log).
     */
    static native int run(String library, String entry, String[] argv, String logPath, String[] environment);

    /** Calls a program's stop function if this process runs the program; false otherwise. */
    static native boolean stop(String library, String entry);

    /**
     * The recorder's service, idle: listens on the abstract socket of this name until the gateway asks for a recording,
     * and returns the recorder's arguments; null if the socket could not be opened (Section 159.24).
     */
    static native String[] waitRecorder(String socketName);

    /**
     * The recorder's service, taken: tells the gateway this process's number, runs the recorder's entry function with
     * its output in the recording's log, which came with the request, and tells the gateway its exit status.
     */
    static native int runRecorder(String library, String entry, String[] argv, String[] environment);

    /**
     * Reports the media stream's volume on the engine's output into the engine (interfaces.md, Section 27.7; Section
     * 159.31): whether it is known, Android's mute, the level in dB and the index over the largest index. False unless
     * this process runs the engine.
     */
    static native boolean reportOutputVolume(boolean known, boolean mute, double db, double scalar);

    /**
     * Reports the effects on the engine's capture into the engine (interfaces.md, Section 27.7): whether they are
     * known, the tags aec, ns, agc and other separated by commas, and whether Android silences the capture. False
     * unless this process runs the engine.
     */
    static native boolean reportInputEffects(boolean known, String tags, boolean silenced);

    /** AAudio's device id of the engine's open output, which AudioDeviceInfo.getId() gives; 0 while none is open. */
    static native int outputDeviceId();

    /**
     * Reports the devices that Android lists for one direction into the engine (Section 159.34; interfaces.md,
     * Section 27.7): one line per device, AAudio's id, a tab and the name, as UTF-8. False unless this process runs
     * the engine.
     */
    static native boolean reportDevices(boolean capture, byte[] utf8Lines);
}

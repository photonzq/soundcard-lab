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
     * and keeps the recorder's arguments in the bridge, as the bytes the gateway sent; false if the socket could not be
     * opened (Sections 159.24 and 159.55).
     */
    static native boolean waitRecorder(String socketName);

    /**
     * The recorder's service, taken: tells the gateway this process's number, runs the recorder's entry function with
     * the arguments that waitRecorder kept and its output in the recording's log, which came with the request, and tells
     * the gateway its exit status.
     */
    static native int runRecorder(String library, String entry, String[] environment);

    /**
     * Reports the media stream's volume on the engine's output into the engine (interfaces.md, Section 27.7; Section
     * 159.31): the output device it was read for, whether it is known, Android's mute, the level in dB and the index
     * over the largest index. The engine takes it only while that device is still its open output. False unless this
     * process runs the engine.
     */
    static native boolean reportOutputVolume(int deviceId, boolean known, boolean mute, double db, double scalar);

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

    /**
     * The gateway's request to be announced (Section 159.37; interfaces.md, Section 27.8): the port, a tab and the
     * instance name, as UTF-8; null while there is none or this process does not run the gateway.
     */
    static native byte[] gatewayAnnounceRequest();

    /**
     * The outcome of the registration with NsdManager, which the gateway writes on its console: kind 1 with the name
     * announced, kind 2 with the reason it failed, each as UTF-8. False unless this process runs the gateway.
     */
    static native boolean gatewayAnnounceOutcome(int kind, byte[] gotUtf8, byte[] reasonUtf8);
}

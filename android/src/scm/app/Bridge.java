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
}

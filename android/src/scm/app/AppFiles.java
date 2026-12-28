package scm.app;

import android.content.Context;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

/**
 * The app's folders and the programs' files in them (framework_plan.md, Section 159.23). All of the app's processes
 * share them: each program's service writes its program's log and state, and the activity reads them.
 */
final class AppFiles {
    /** The programs' HOME: the gateway's recordings and settings and the engine's FFT wisdom live under it. */
    final File home;
    /** Each program's log, its standard output and error, which the activity shows as the console, and its state. */
    final File logs;
    /** The pages, unpacked from the APK's assets for the gateway's --web. */
    final File web;
    /** The time of the APK whose pages lie in web. */
    final File webStamp;
    /** The programs' TMPDIR. */
    final File temp;

    AppFiles(Context context) {
        File files = context.getFilesDir();
        home = new File(files, "home");
        logs = new File(files, "logs");
        web = new File(files, "web");
        webStamp = new File(files, "web.stamp");
        temp = context.getCacheDir();
    }

    File log(String program) {
        return new File(logs, program + ".log");
    }

    /** The program's state: "running PID" while it runs, "ended STATUS" once its entry function has returned. */
    File state(String program) {
        return new File(logs, program + ".state");
    }

    /**
     * The environment a program starts with. HOME alone places what the programs keep: the gateway's folders
     * (record_files.cpp, defaults.cpp) and the engine's FFT wisdom (fft.cpp) fall back on HOME when no XDG_ variable is
     * set, and an app's process has none.
     */
    String[] environment() {
        return new String[] {"HOME=" + home.getPath(), "TMPDIR=" + temp.getPath()};
    }

    static void write(File file, String text, boolean append) {
        try (OutputStream out = new FileOutputStream(file, append)) {
            out.write(text.getBytes(StandardCharsets.UTF_8));
        } catch (IOException e) {
            // a file that cannot be written leaves the console or the state as they were; nothing else depends on it
        }
    }

    /**
     * Writes a program's state (state()), replacing the file in one step: the text goes to a file beside it, which is
     * then renamed over it, so that a reader finds the old state or the new one, never the empty file that a truncating
     * write leaves for a moment (framework_plan.md, Section 159.55, claim 6). A rename within one folder replaces the
     * target atomically on Linux's file systems; if it fails, the state is written in place as before.
     */
    static void writeState(File file, String text) {
        final File next = new File(file.getPath() + ".next");
        write(next, text, false);
        if (!next.renameTo(file)) write(file, text, false);
    }

    /** A small file's text, or "" if it cannot be read. */
    static String read(File file) {
        try (InputStream in = new FileInputStream(file)) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[4096];
            int n;
            while ((n = in.read(buffer)) > 0) out.write(buffer, 0, n);
            return new String(out.toByteArray(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            return "";
        }
    }
}

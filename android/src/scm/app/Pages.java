package scm.app;

import android.content.Context;
import android.content.res.AssetManager;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

/**
 * The gateway's pages (framework_plan.md, Section 159.23): the APK carries frontend/web as its assets under web/, and
 * the gateway reads them from a folder, so they are copied into the app's files once per installed APK.
 */
final class Pages {
    private Pages() {}

    /** Unpacks the pages unless the installed APK's are there already; null, or why it failed. */
    static String unpack(Context context, AppFiles files) {
        try {
            final String stamp =
                Long.toString(context.getPackageManager().getPackageInfo(context.getPackageName(), 0).lastUpdateTime);
            if (files.web.isDirectory() && stamp.equals(AppFiles.read(files.webStamp).trim())) return null;
            delete(files.web);
            copy(context.getAssets(), "web", files.web);
            AppFiles.write(files.webStamp, stamp, false);
            return null;
        } catch (Exception e) {
            return "The app could not unpack the pages: " + e;
        }
    }

    /** An asset is a folder if it lists children; the pages hold no empty folder. */
    private static void copy(AssetManager assets, String path, File to) throws IOException {
        final String[] children = assets.list(path);
        if (children == null || children.length == 0) {
            try (InputStream in = assets.open(path); OutputStream out = new FileOutputStream(to)) {
                final byte[] buffer = new byte[65536];
                int n;
                while ((n = in.read(buffer)) > 0) out.write(buffer, 0, n);
            }
            return;
        }
        if (!to.isDirectory() && !to.mkdirs()) throw new IOException("cannot make " + to);
        for (String child : children) copy(assets, path + "/" + child, new File(to, child));
    }

    private static void delete(File file) {
        final File[] children = file.listFiles();
        if (children != null) {
            for (File child : children) delete(child);
        }
        file.delete();
    }
}

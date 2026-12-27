package com.termux.app;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.system.Os;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * Applies the small set of bootstrap-owned files shipped in assets/lunar-overlay.zip
 * onto an already extracted Termux prefix whenever the APK versionCode changes.
 * Keeps .bashrc, the login hook and opencode-update current across in-place updates
 * without touching user packages, ~/Lunar or ~/.bash_aliases.
 */
public final class LunarOverlay {
    private static final String FILES_DIR = "/data/data/com.termux/files";
    private static final String PREFIX_DIR = FILES_DIR + "/usr";
    private static final String VERSION_FILE = PREFIX_DIR + "/var/lib/lunar-overlay.version";

    private LunarOverlay() {}

    public static void apply(Context context) {
        try {
            File usr = new File(PREFIX_DIR);
            File home = new File(FILES_DIR + "/home");
            if (context == null || !usr.isDirectory() || !home.isDirectory()) return;

            int versionCode;
            try {
                PackageInfo info = context.getPackageManager().getPackageInfo(context.getPackageName(), 0);
                versionCode = info.versionCode;
            } catch (Throwable t) {
                return;
            }
            if (versionCode <= 0) return;

            String version = String.valueOf(versionCode);
            File marker = new File(VERSION_FILE);
            if (marker.isFile() && version.equals(readFirstLine(marker))) return;

            InputStream asset = context.getAssets().open("lunar-overlay.zip");
            ZipInputStream zis = new ZipInputStream(asset);
            byte[] buffer = new byte[8192];
            try {
                ZipEntry entry;
                while ((entry = zis.getNextEntry()) != null) {
                    if (entry.isDirectory()) continue;
                    String name = entry.getName();
                    if (name == null || name.length() == 0 || name.charAt(0) == '/' || name.contains("..")) continue;

                    File base;
                    if (name.startsWith("home/")) {
                        base = new File(FILES_DIR);
                    } else if (name.startsWith("bin/") || name.startsWith("etc/") || name.startsWith("var/")) {
                        base = new File(PREFIX_DIR);
                    } else {
                        continue;
                    }

                    File out = new File(base, name);
                    File parent = out.getParentFile();
                    if (parent != null) parent.mkdirs();

                    FileOutputStream fos = new FileOutputStream(out);
                    try {
                        int read;
                        while ((read = zis.read(buffer)) > 0) {
                            fos.write(buffer, 0, read);
                        }
                    } finally {
                        fos.close();
                    }

                    try {
                        if (name.startsWith("bin/")) {
                            Os.chmod(out.getAbsolutePath(), 0700);
                        } else {
                            Os.chmod(out.getAbsolutePath(), 0644);
                        }
                    } catch (Throwable ignored) {
                    }
                }
            } finally {
                try { zis.close(); } catch (Throwable ignored) {}
            }

            File markerParent = marker.getParentFile();
            if (markerParent != null) markerParent.mkdirs();
            File tmp = new File(VERSION_FILE + ".tmp");
            FileOutputStream mos = new FileOutputStream(tmp);
            try {
                mos.write((version + "\n").getBytes("US-ASCII"));
            } finally {
                mos.close();
            }
            if (!tmp.renameTo(marker)) {
                FileOutputStream mos2 = new FileOutputStream(marker);
                try {
                    mos2.write((version + "\n").getBytes("US-ASCII"));
                } finally {
                    mos2.close();
                }
                tmp.delete();
            }
        } catch (Throwable ignored) {
            // Never break app startup because of the overlay.
        }
    }

    private static String readFirstLine(File file) {
        BufferedReader reader = null;
        try {
            reader = new BufferedReader(new InputStreamReader(new FileInputStream(file), "US-ASCII"));
            String line = reader.readLine();
            return line == null ? null : line.trim();
        } catch (Throwable t) {
            return null;
        } finally {
            if (reader != null) {
                try { reader.close(); } catch (Throwable ignored) {}
            }
        }
    }
}

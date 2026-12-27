package com.termux.app;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.os.Build;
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
 * Keeps .bashrc, hooks, configs and opencode-update current across in-place updates
 * without touching user packages, ~/Lunar sources or ~/.bash_aliases.
 */
public final class LunarOverlay {
    private static final String FILES_DIR = "/data/data/com.termux/files";
    private static final String PREFIX_DIR = FILES_DIR + "/usr";
    private static final String HOME_DIR = FILES_DIR + "/home";
    private static final String VERSION_FILE = PREFIX_DIR + "/var/lib/lunar-overlay.version";
    private static final String DEBUG_LOG = HOME_DIR + "/.lunar/overlay.log";
    private static final int FALLBACK_VERSION_CODE = 1007;

    private LunarOverlay() {}

    public static void apply(Context context) {
        try {
            File usr = new File(PREFIX_DIR);
            File home = new File(HOME_DIR);
            if (context == null || !usr.isDirectory() || !home.isDirectory()) return;

            int versionCode = readVersionCode(context);
            if (versionCode <= 0) versionCode = FALLBACK_VERSION_CODE;

            String version = String.valueOf(versionCode);
            File marker = new File(VERSION_FILE);
            if (marker.isFile() && version.equals(readFirstLine(marker))) return;

            boolean failed = false;
            InputStream asset = null;
            ZipInputStream zis = null;
            try {
                asset = context.getAssets().open("lunar-overlay.zip");
                zis = new ZipInputStream(asset);
                byte[] buffer = new byte[8192];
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
                    if (parent != null && !parent.isDirectory()) parent.mkdirs();

                    File tmp = new File(out.getAbsolutePath() + ".lunar-tmp");
                    FileOutputStream fos = null;
                    try {
                        fos = new FileOutputStream(tmp);
                        int read;
                        while ((read = zis.read(buffer)) > 0) {
                            fos.write(buffer, 0, read);
                        }
                        fos.close();
                        fos = null;
                        if (out.exists()) out.delete();
                        if (!tmp.renameTo(out)) {
                            FileInputStream fis = new FileInputStream(tmp);
                            FileOutputStream direct = new FileOutputStream(out);
                            try {
                                int r;
                                while ((r = fis.read(buffer)) > 0) direct.write(buffer, 0, r);
                            } finally {
                                try { fis.close(); } catch (Throwable ignored) {}
                                try { direct.close(); } catch (Throwable ignored) {}
                            }
                            tmp.delete();
                        }
                    } catch (Throwable t) {
                        failed = true;
                        log(context, "write " + name + ": " + t);
                        if (fos != null) {
                            try { fos.close(); } catch (Throwable ignored) {}
                        }
                        tmp.delete();
                        continue;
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
            } catch (Throwable t) {
                failed = true;
                log(context, "overlay stream: " + t);
            } finally {
                if (zis != null) {
                    try { zis.close(); } catch (Throwable ignored) {}
                }
                if (asset != null) {
                    try { asset.close(); } catch (Throwable ignored) {}
                }
            }

            if (failed) {
                log(context, "overlay had failures for " + version + ", will retry next open");
                return;
            }

            File markerParent = marker.getParentFile();
            if (markerParent != null && !markerParent.isDirectory()) markerParent.mkdirs();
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
        } catch (Throwable t) {
            log(context, "apply: " + t);
        }
    }

    private static int readVersionCode(Context context) {
        try {
            PackageInfo info = context.getPackageManager().getPackageInfo(context.getPackageName(), 0);
            long code;
            if (Build.VERSION.SDK_INT >= 28) {
                code = info.getLongVersionCode();
            } else {
                code = info.versionCode;
            }
            if (code > Integer.MAX_VALUE) code = Integer.MAX_VALUE;
            return (int) code;
        } catch (Throwable t) {
            return 0;
        }
    }

    private static void log(Context context, String message) {
        try {
            File logFile = new File(DEBUG_LOG);
            File parent = logFile.getParentFile();
            if (parent != null && !parent.isDirectory()) parent.mkdirs();
            FileOutputStream out = new FileOutputStream(logFile, true);
            try {
                out.write((message + "\n").getBytes("UTF-8"));
            } finally {
                out.close();
            }
        } catch (Throwable ignored) {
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

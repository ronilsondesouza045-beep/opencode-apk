package com.termux.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.ProgressDialog;
import android.content.ClipData;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageInfo;
import android.net.Uri;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Locale;

/**
 * In-app update interface for opencode APK.
 *
 * Opens a native dialog over whatever is on screen (including a running
 * opencode TUI) when a newer release exists on GitHub, shows the changelog
 * and installs the new APK over the top. Also shows the changelog once
 * after the APK itself has been updated (even if the install came from
 * outside the app).
 */
public final class LunarUpdateUI {
    private static final String META_URL = "https://github.com/ronilsondesouza045-beep/opencode-apk/releases/latest/download/update.json";
    private static final String APK_URL = "https://github.com/ronilsondesouza045-beep/opencode-apk/releases/latest/download/opencode.apk";
    private static final String PREFS_NAME = "lunar_update";
    private static final String KEY_SEEN = "seen_version";
    private static final String TMP_DIR = "/data/data/com.termux/files/usr/tmp";
    private static final long RECHECK_MS = 60000L;

    private static boolean s_checking;
    private static boolean s_downloading;
    private static long s_last_check_ms;
    private static int s_dismissed_code;

    private LunarUpdateUI() {}

    public static void check(final Activity activity) {
        if (activity == null || activity.isFinishing()) return;
        try {
            LunarOverlay.apply(activity);
        } catch (Throwable ignored) {
        }
        final long now = System.currentTimeMillis();
        synchronized (LunarUpdateUI.class) {
            if (s_checking || s_downloading) return;
            if (s_last_check_ms != 0 && now - s_last_check_ms < RECHECK_MS) return;
            s_checking = true;
            s_last_check_ms = now;
        }
        Thread t = new Thread(new Runnable() {
            @Override public void run() {
                try {
                    doCheck(activity);
                } catch (Throwable ignored) {
                } finally {
                    synchronized (LunarUpdateUI.class) {
                        s_checking = false;
                    }
                }
            }
        }, "lunar-update-check");
        t.setDaemon(true);
        t.start();
    }

    private static void doCheck(final Activity activity) {
        String raw = httpGetString(META_URL, 8000, 12000);
        if (raw == null) return;

        final JSONObject meta;
        try {
            meta = new JSONObject(raw);
        } catch (Throwable t) {
            return;
        }
        final int remoteCode = meta.optInt("versionCode", 0);
        if (remoteCode <= 0) return;
        final String remoteName = meta.optString("versionName", "");
        final String release = meta.optString("release", "");
        final String changelog = formatChangelog(meta.optJSONArray("changelog"));

        int installedCode = 0;
        String installedName = "";
        try {
            PackageInfo info = activity.getPackageManager().getPackageInfo(activity.getPackageName(), 0);
            long code = Build.VERSION.SDK_INT >= 28 ? info.getLongVersionCode() : info.versionCode;
            if (code > Integer.MAX_VALUE) code = Integer.MAX_VALUE;
            installedCode = (int) code;
            installedName = info.versionName == null ? "" : info.versionName;
        } catch (Throwable ignored) {
        }
        final int installed = installedCode;
        final String installedLabel = installedName;

        SharedPreferences prefs = activity.getApplicationContext().getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        final int seen = prefs.getInt(KEY_SEEN, 0);

        if (remoteCode > installed) {
            if (remoteCode == s_dismissed_code) return;

            final String title = "Atualização disponível" + (release.length() > 0 ? " - " + release : "");
            StringBuilder sb = new StringBuilder();
            sb.append("Instalada: ").append(installedLabel).append(" (").append(installed).append(")\n");
            sb.append("Nova: ").append(remoteName).append(" (").append(remoteCode).append(")\n\n");
            sb.append("O que mudou:\n").append(changelog);
            final String message = sb.toString();

            activity.runOnUiThread(new Runnable() {
                @Override public void run() {
                    if (activity.isFinishing() || activity.isDestroyed()) return;
                    try {
                        AlertDialog dialog = new AlertDialog.Builder(activity)
                                .setTitle(title)
                                .setMessage(message)
                                .setPositiveButton("Atualizar agora", new DialogInterface.OnClickListener() {
                                    @Override public void onClick(DialogInterface d, int which) {
                                        markSeen(activity, remoteCode);
                                        startDownload(activity, remoteName);
                                    }
                                })
                                .setNegativeButton("Depois", new DialogInterface.OnClickListener() {
                                    @Override public void onClick(DialogInterface d, int which) {
                                        s_dismissed_code = remoteCode;
                                    }
                                })
                                .setOnCancelListener(new DialogInterface.OnCancelListener() {
                                    @Override public void onCancel(DialogInterface d) {
                                        s_dismissed_code = remoteCode;
                                    }
                                })
                                .create();
                        dialog.show();
                    } catch (Throwable ignored) {
                    }
                }
            });
            return;
        }

        if (installed > seen) {
            StringBuilder sb = new StringBuilder();
            sb.append("Versão instalada: ").append(installedLabel).append(" (").append(installed).append(")\n\n");
            sb.append("O que mudou:\n").append(changelog);
            final String message = sb.toString();

            activity.runOnUiThread(new Runnable() {
                @Override public void run() {
                    if (activity.isFinishing() || activity.isDestroyed()) return;
                    try {
                        AlertDialog dialog = new AlertDialog.Builder(activity)
                                .setTitle("opencode atualizado")
                                .setMessage(message)
                                .setPositiveButton("OK", null)
                                .setOnDismissListener(new DialogInterface.OnDismissListener() {
                                    @Override public void onDismiss(DialogInterface d) {
                                        markSeen(activity, installed);
                                    }
                                })
                                .create();
                        dialog.show();
                    } catch (Throwable ignored) {
                    }
                }
            });
        }
    }

    private static void startDownload(final Activity activity, final String remoteName) {
        synchronized (LunarUpdateUI.class) {
            if (s_downloading) return;
            s_downloading = true;
        }

        final ProgressDialog dialog;
        try {
            dialog = new ProgressDialog(activity);
            dialog.setTitle("Baixando atualização");
            dialog.setMessage(remoteName != null && remoteName.length() > 0 ? remoteName : "opencode.apk");
            dialog.setProgressStyle(ProgressDialog.STYLE_HORIZONTAL);
            dialog.setIndeterminate(true);
            dialog.setCancelable(false);
            dialog.show();
        } catch (Throwable t) {
            synchronized (LunarUpdateUI.class) {
                s_downloading = false;
            }
            return;
        }

        Thread t = new Thread(new Runnable() {
            @Override public void run() {
                File part = new File(TMP_DIR, "opencode-update.apk.part");
                File apk = new File(TMP_DIR, "opencode-update.apk");
                String error = null;
                try {
                    File dir = new File(TMP_DIR);
                    if (!dir.isDirectory() && !dir.mkdirs()) {
                        throw new Exception("não foi possível criar " + TMP_DIR);
                    }
                    if (part.exists()) part.delete();
                    if (apk.exists()) apk.delete();

                    HttpURLConnection conn = openFollow(APK_URL, 15000, 30000);
                    try {
                        int code = conn.getResponseCode();
                        if (code != 200) throw new Exception("HTTP " + code);
                        int length = conn.getContentLength();
                        InputStream in = new BufferedInputStream(conn.getInputStream(), 65536);
                        OutputStream out = new FileOutputStream(part);
                        long total = 0;
                        long lastUi = 0;
                        int read;
                        byte[] buf = new byte[65536];
                        try {
                            while ((read = in.read(buf)) > 0) {
                                out.write(buf, 0, read);
                                total += read;
                                long now = System.currentTimeMillis();
                                if (now - lastUi >= 200 || (length > 0 && total >= length)) {
                                    lastUi = now;
                                    updateProgress(activity, dialog, total, length);
                                }
                            }
                        } finally {
                            try { out.close(); } catch (Throwable ignored) {}
                            try { in.close(); } catch (Throwable ignored) {}
                        }
                        if (total <= 0) throw new Exception("arquivo vazio");
                        if (length > 0 && total != length) throw new Exception("download incompleto");
                    } finally {
                        conn.disconnect();
                    }

                    if (!isApk(part)) throw new Exception("arquivo baixado inválido");
                    if (!part.renameTo(apk)) {
                        copyFile(part, apk);
                        part.delete();
                    }
                } catch (Throwable ex) {
                    error = ex.getMessage() == null ? ex.getClass().getSimpleName() : ex.getMessage();
                } finally {
                    synchronized (LunarUpdateUI.class) {
                        s_downloading = false;
                    }
                }

                final String err = error;
                activity.runOnUiThread(new Runnable() {
                    @Override public void run() {
                        try {
                            if (dialog.isShowing()) dialog.dismiss();
                        } catch (Throwable ignored) {
                        }
                        if (activity.isFinishing() || activity.isDestroyed()) return;
                        if (err != null) {
                            showError(activity, "Falha ao baixar a atualização", err);
                            return;
                        }
                        launchInstaller(activity, new File(TMP_DIR, "opencode-update.apk"));
                    }
                });
            }
        }, "lunar-update-download");
        t.setDaemon(true);
        t.start();
    }

    private static void updateProgress(final Activity activity, final ProgressDialog dialog, final long total, final int length) {
        try {
            activity.runOnUiThread(new Runnable() {
                @Override public void run() {
                    try {
                        if (dialog == null || !dialog.isShowing()) return;
                        dialog.setIndeterminate(false);
                        if (length > 0) {
                            int pct = (int) Math.min(100L, (total * 100L) / length);
                            dialog.setProgress(pct);
                            dialog.setMessage(String.format(Locale.US, "%.1f MB de %.1f MB", total / 1048576.0, length / 1048576.0));
                        } else {
                            dialog.setMessage(String.format(Locale.US, "%.1f MB", total / 1048576.0));
                        }
                    } catch (Throwable ignored) {
                    }
                }
            });
        } catch (Throwable ignored) {
        }
    }

    private static void launchInstaller(Activity activity, File apk) {
        try {
            Uri uri = Uri.parse("content://com.termux.files" + apk.getAbsolutePath());
            Intent intent = new Intent(Intent.ACTION_VIEW);
            intent.setDataAndType(uri, "application/vnd.android.package-archive");
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
            intent.setClipData(ClipData.newRawUri("opencode.apk", uri));
            activity.startActivity(intent);
        } catch (Throwable t) {
            showError(activity, "Não foi possível abrir o instalador",
                    "O APK foi baixado em: " + apk.getAbsolutePath() + "\nInstale-o manualmente.");
        }
    }

    private static void showError(Activity activity, String title, String message) {
        try {
            if (activity.isFinishing() || activity.isDestroyed()) return;
            new AlertDialog.Builder(activity)
                    .setTitle(title)
                    .setMessage(message)
                    .setPositiveButton("OK", null)
                    .show();
        } catch (Throwable ignored) {
        }
    }

    private static void markSeen(Activity activity, int code) {
        try {
            activity.getApplicationContext()
                    .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                    .edit()
                    .putInt(KEY_SEEN, code)
                    .apply();
        } catch (Throwable ignored) {
        }
    }

    private static String formatChangelog(JSONArray arr) {
        if (arr == null || arr.length() == 0) return "- (sem notas)";
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < arr.length(); i++) {
            String item = arr.optString(i, "");
            if (item == null || item.length() == 0) continue;
            if (sb.length() > 0) sb.append('\n');
            sb.append("- ").append(item);
        }
        return sb.length() == 0 ? "- (sem notas)" : sb.toString();
    }

    private static String httpGetString(String url, int connectTimeout, int readTimeout) {
        HttpURLConnection conn = null;
        try {
            conn = openFollow(url, connectTimeout, readTimeout);
            if (conn.getResponseCode() != 200) return null;
            InputStream in = conn.getInputStream();
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int read;
            int total = 0;
            try {
                while ((read = in.read(buf)) > 0) {
                    total += read;
                    if (total > 1048576) break;
                    bos.write(buf, 0, read);
                }
            } finally {
                try { in.close(); } catch (Throwable ignored) {}
            }
            return new String(bos.toByteArray(), "UTF-8");
        } catch (Throwable t) {
            return null;
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private static HttpURLConnection openFollow(String url, int connectTimeout, int readTimeout) throws Exception {
        String current = url;
        for (int i = 0; i < 6; i++) {
            HttpURLConnection conn = (HttpURLConnection) new URL(current).openConnection();
            conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(connectTimeout);
            conn.setReadTimeout(readTimeout);
            conn.setRequestProperty("User-Agent", "opencode-apk-updater");
            conn.setRequestProperty("Cache-Control", "no-cache");
            conn.setRequestProperty("Accept", "*/*");
            int code = conn.getResponseCode();
            if (code == 301 || code == 302 || code == 303 || code == 307 || code == 308) {
                String location = conn.getHeaderField("Location");
                conn.disconnect();
                if (location == null || location.length() == 0) throw new Exception("redirecionamento sem destino");
                current = new URL(new URL(current), location).toString();
                continue;
            }
            return conn;
        }
        throw new Exception("excesso de redirecionamentos");
    }

    private static boolean isApk(File file) {
        FileInputStream in = null;
        try {
            if (file == null || !file.isFile() || file.length() < 4) return false;
            in = new FileInputStream(file);
            int a = in.read();
            int b = in.read();
            return a == 0x50 && b == 0x4B;
        } catch (Throwable t) {
            return false;
        } finally {
            if (in != null) {
                try { in.close(); } catch (Throwable ignored) {}
            }
        }
    }

    private static void copyFile(File src, File dst) throws Exception {
        FileInputStream in = new FileInputStream(src);
        FileOutputStream out = new FileOutputStream(dst);
        try {
            byte[] buf = new byte[65536];
            int read;
            while ((read = in.read(buf)) > 0) {
                out.write(buf, 0, read);
            }
        } finally {
            try { in.close(); } catch (Throwable ignored) {}
            try { out.close(); } catch (Throwable ignored) {}
        }
    }
}

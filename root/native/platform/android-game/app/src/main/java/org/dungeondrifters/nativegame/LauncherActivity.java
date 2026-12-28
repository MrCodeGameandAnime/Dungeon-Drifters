package org.dungeondrifters.nativegame;

import android.app.Activity;
import android.content.Intent;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.Gravity;
import android.view.ViewTreeObserver;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Iterator;
import org.json.JSONObject;

public final class LauncherActivity extends Activity {
    private static final long SPLASH_VISIBLE_MS = 900;
    private ViewGroup startup;
    private long firstFrameAt = -1;
    private boolean resumed, prepared, launched, destroyed;
    private final Runnable launchWhenReady = this::maybeLaunch;

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        // A second launcher intent must not replace or cover a running game.
        if (!isTaskRoot() && Intent.ACTION_MAIN.equals(getIntent().getAction())
                && getIntent().hasCategory(Intent.CATEGORY_LAUNCHER)) {
            finish();
            return;
        }
        getWindow().setBackgroundDrawable(new ColorDrawable(Color.rgb(13, 27, 25)));
        LinearLayout layout = new LinearLayout(this);
        startup = layout;
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setGravity(Gravity.CENTER);
        ImageView logo = new ImageView(this);
        logo.setScaleType(ImageView.ScaleType.FIT_CENTER);
        logo.setContentDescription("Dungeon Drifters");
        try (InputStream input = getAssets().open("dd-game/art/ui/logo.png")) {
            BitmapFactory.Options options = new BitmapFactory.Options();
            options.inSampleSize = 2;
            logo.setImageBitmap(BitmapFactory.decodeStream(input, null, options));
        } catch (java.io.IOException ignored) {
            logo.setVisibility(android.view.View.GONE);
        }
        int logoHeight = Math.round(140 * getResources().getDisplayMetrics().density);
        layout.addView(logo, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, logoHeight));
        TextView status = new TextView(this);
        status.setGravity(Gravity.CENTER);
        status.setText("Preparing Dungeon Drifters...");
        status.setTextColor(Color.rgb(242, 234, 213));
        status.setTextSize(16);
        layout.addView(status, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        layout.getViewTreeObserver().addOnPreDrawListener(new ViewTreeObserver.OnPreDrawListener() {
            @Override public boolean onPreDraw() {
                layout.getViewTreeObserver().removeOnPreDrawListener(this);
                // The next frame callback follows the first drawing traversal.
                layout.postOnAnimation(() -> {
                    if (destroyed || firstFrameAt >= 0) return;
                    firstFrameAt = SystemClock.uptimeMillis();
                    maybeLaunch();
                });
                return true;
            }
        });
        setContentView(layout);
        new Thread(() -> {
            try {
                prepare();
                runOnUiThread(() -> {
                    prepared = true;
                    maybeLaunch();
                });
            } catch (Exception error) {
                runOnUiThread(() -> {
                    if (!destroyed) status.setText("Game data could not be prepared: " + error.getMessage());
                });
            }
        }, "dd-game-assets").start();
    }

    @Override protected void onResume() {
        super.onResume();
        resumed = true;
        maybeLaunch();
    }

    @Override protected void onPause() {
        resumed = false;
        if (startup != null) startup.removeCallbacks(launchWhenReady);
        super.onPause();
    }

    @Override protected void onDestroy() {
        destroyed = true;
        if (startup != null) startup.removeCallbacks(launchWhenReady);
        super.onDestroy();
    }

    private void maybeLaunch() {
        if (destroyed || launched || isFinishing() || !resumed || !prepared || firstFrameAt < 0 || startup == null)
            return;
        long remaining = SPLASH_VISIBLE_MS - (SystemClock.uptimeMillis() - firstFrameAt);
        startup.removeCallbacks(launchWhenReady);
        if (remaining > 0) {
            startup.postDelayed(launchWhenReady, remaining);
            return;
        }
        launched = true;
        Intent game = new Intent(this, GameActivity.class);
        game.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        startActivity(game);
        finish();
    }

    private static String hex(byte[] bytes) {
        StringBuilder result = new StringBuilder();
        for (byte value : bytes) result.append(String.format("%02x", value & 255));
        return result.toString();
    }

    private void prepare() throws Exception {
        synchronized (LauncherActivity.class) {
            byte[] manifest;
            try (InputStream input = getAssets().open("dd-game/game-manifest.json")) {
                java.io.ByteArrayOutputStream bytes = new java.io.ByteArrayOutputStream();
                byte[] buffer = new byte[65536];
                for (int n; (n = input.read(buffer)) != -1;) bytes.write(buffer, 0, n);
                manifest = bytes.toByteArray();
            }
            String hash = hex(MessageDigest.getInstance("SHA-256").digest(manifest));
            File parent = getFilesDir();
            File current = new File(parent, "dd-game");
            File marker = new File(current, ".manifest-sha256");
            if (marker.isFile() && new String(java.nio.file.Files.readAllBytes(marker.toPath()),
                    StandardCharsets.UTF_8).equals(hash)) return;
            File next = new File(parent, "dd-game.next");
            File old = new File(parent, "dd-game.old");
            removeGenerated(parent, next);
            if (!next.mkdir()) throw new java.io.IOException("Cannot create game data directory");
            JSONObject files = new JSONObject(new String(manifest, StandardCharsets.UTF_8));
            Iterator<String> names = files.keys();
            byte[] buffer = new byte[65536];
            while (names.hasNext()) {
                String name = names.next();
                File target = new File(next, name);
                if (!target.getCanonicalPath().startsWith(next.getCanonicalPath() + File.separator))
                    throw new java.io.IOException("Invalid game asset path");
                File directory = target.getParentFile();
                if (!directory.isDirectory() && !directory.mkdirs()) throw new java.io.IOException("Cannot create asset directory");
                MessageDigest digest = MessageDigest.getInstance("SHA-256");
                try (InputStream input = getAssets().open("dd-game/" + name);
                     FileOutputStream output = new FileOutputStream(target)) {
                    for (int n; (n = input.read(buffer)) != -1;) {
                        digest.update(buffer, 0, n);
                        output.write(buffer, 0, n);
                    }
                }
                if (!hex(digest.digest()).equals(files.getString(name)))
                    throw new java.io.IOException("Asset checksum mismatch: " + name);
            }
            try (FileOutputStream output = new FileOutputStream(new File(next, ".manifest-sha256"))) {
                output.write(hash.getBytes(StandardCharsets.UTF_8));
                output.getFD().sync();
            }
            removeGenerated(parent, old);
            if (current.exists() && !current.renameTo(old)) throw new java.io.IOException("Cannot retain previous game data");
            if (!next.renameTo(current)) {
                if (old.exists()) old.renameTo(current);
                throw new java.io.IOException("Cannot activate game data");
            }
            removeGenerated(parent, old);
        }
    }

    private static void removeGenerated(File parent, File directory) throws Exception {
        String name = directory.getName();
        if ((!name.equals("dd-game.next") && !name.equals("dd-game.old")) ||
                !directory.getCanonicalFile().getParentFile().equals(parent.getCanonicalFile()))
            throw new java.io.IOException("Unsafe game data cleanup");
        removeTree(directory);
    }

    private static void removeTree(File file) throws Exception {
        if (!file.exists()) return;
        File[] children = file.listFiles();
        if (children != null) for (File child : children) removeTree(child);
        if (!file.delete()) throw new java.io.IOException("Cannot remove generated game data");
    }
}

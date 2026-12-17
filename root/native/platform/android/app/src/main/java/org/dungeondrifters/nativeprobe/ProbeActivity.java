package org.dungeondrifters.nativeprobe;

import android.app.Activity;
import android.content.res.AssetManager;
import android.os.Bundle;
import android.os.Debug;
import android.util.Base64;
import android.view.WindowManager;
import android.widget.TextView;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.util.Iterator;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;

public final class ProbeActivity extends Activity {
    private static final ExecutorService VM = Executors.newSingleThreadExecutor();
    static { System.loadLibrary("dd_native_android"); }
    private static native int runProbe(String packagePath, String tracePath, boolean soak,
                                       boolean settlement, boolean missingModule, boolean extended,
                                       String restoreRequest);

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        TextView status = new TextView(this);
        status.setText("Running DD native N0 probe...");
        setContentView(status);
        boolean soak = getIntent().getBooleanExtra("soak", false);
        boolean settlement = getIntent().getBooleanExtra("settlement", false);
        boolean missingModule = getIntent().getBooleanExtra("missing_module", false);
        boolean extended = getIntent().getBooleanExtra("extended", false);
        String restoreB64 = getIntent().getStringExtra("restore_b64");
        VM.execute(() -> {
            String result;
            try {
                File root = unpack();
                File trace = new File(getFilesDir(), "n0-reference.trace");
                String restoreRequest = restoreB64 == null ? null : new String(
                    Base64.decode(restoreB64, Base64.DEFAULT), java.nio.charset.StandardCharsets.UTF_8);
                int code = runProbe(root.getAbsolutePath(), trace.getAbsolutePath(), soak,
                    settlement, missingModule, extended, restoreRequest);
                Debug.MemoryInfo memory = new Debug.MemoryInfo();
                Debug.getMemoryInfo(memory);
                try (FileOutputStream out = new FileOutputStream(trace, true)) {
                    String stats = "DD_NATIVE|PROCESS_MEMORY|native_heap=" +
                        Debug.getNativeHeapAllocatedSize() + "|pss_kib=" + memory.getTotalPss() + "\n";
                    out.write(stats.getBytes(java.nio.charset.StandardCharsets.UTF_8));
                }
                result = "N0 probe exit: " + code + "\nTrace: n0-reference.trace";
            } catch (Exception error) {
                result = "N0 probe failed: " + error.getClass().getSimpleName() + ": " + error.getMessage();
            }
            final String message = result;
            runOnUiThread(() -> {
                status.setText(message);
                getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            });
        });
    }

    private File unpack() throws Exception {
        AssetManager assets = getAssets();
        byte[] manifest;
        try (InputStream in = assets.open("manifest.json"); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
            manifest = out.toByteArray();
        }
        String manifestHash = hex(MessageDigest.getInstance("SHA-256").digest(manifest));
        File root = new File(getFilesDir(), "dd-n0/" + manifestHash).getCanonicalFile();
        if (!root.isDirectory() && !root.mkdirs()) throw new IllegalStateException("Cannot create runtime directory");
        JSONObject entries = new JSONObject(new String(manifest, java.nio.charset.StandardCharsets.UTF_8));
        Iterator<String> names = entries.keys();
        while (names.hasNext()) {
            String name = names.next();
            if (name.startsWith("/") || name.contains("\\") || name.contains("..")) {
                throw new IllegalArgumentException("Invalid package path");
            }
            File target = new File(root, name).getCanonicalFile();
            if (!target.getPath().startsWith(root.getPath() + File.separator)) {
                throw new IllegalArgumentException("Package path outside runtime directory");
            }
            File parent = target.getParentFile();
            if (!parent.isDirectory() && !parent.mkdirs()) throw new IllegalStateException("Cannot create package directory");
            File temporary = new File(parent, target.getName() + ".tmp");
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream in = assets.open(name); OutputStream out = Files.newOutputStream(temporary.toPath())) {
                byte[] buffer = new byte[8192];
                int count;
                while ((count = in.read(buffer)) != -1) {
                    digest.update(buffer, 0, count);
                    out.write(buffer, 0, count);
                }
            }
            if (!hex(digest.digest()).equals(entries.getString(name))) {
                throw new IllegalStateException("Package digest mismatch: " + name);
            }
            Files.move(temporary.toPath(), target.toPath(), StandardCopyOption.REPLACE_EXISTING,
                StandardCopyOption.ATOMIC_MOVE);
        }
        return root;
    }

    private static String hex(byte[] bytes) {
        StringBuilder value = new StringBuilder(bytes.length * 2);
        for (byte b : bytes) value.append(String.format(java.util.Locale.ROOT, "%02x", b & 255));
        return value.toString();
    }
}

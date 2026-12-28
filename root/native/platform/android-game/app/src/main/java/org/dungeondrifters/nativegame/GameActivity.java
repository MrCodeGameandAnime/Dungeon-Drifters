package org.dungeondrifters.nativegame;

import android.os.Bundle;
import android.provider.Settings;
import android.util.Log;
import org.libsdl.app.SDLActivity;

public final class GameActivity extends SDLActivity {
    @Override
    public void onCreate(Bundle state) {
        try {
            float duration = Settings.Global.getFloat(getContentResolver(),
                    Settings.Global.ANIMATOR_DURATION_SCALE, 1f);
            boolean reduced = duration == 0f;
            Log.i("DungeonDrifters", "DD_NATIVE|MOTION|android_duration=" + duration + "|reduced=" + reduced);
            android.system.Os.setenv("DD_REDUCED_MOTION", reduced ? "1" : "0", true);
        } catch (android.system.ErrnoException | RuntimeException ignored) {
            Log.w("DungeonDrifters", "DD_NATIVE|MOTION|setting unavailable", ignored);
        }
        super.onCreate(state);
    }

    @Override
    protected String getMainSharedObject() {
        return "libmain.so";
    }
}

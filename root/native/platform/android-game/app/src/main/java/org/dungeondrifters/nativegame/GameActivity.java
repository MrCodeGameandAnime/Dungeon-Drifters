package org.dungeondrifters.nativegame;

import android.os.Bundle;
import android.provider.Settings;
import org.libsdl.app.SDLActivity;

public final class GameActivity extends SDLActivity {
    @Override
    public void onCreate(Bundle state) {
        try {
            float duration = Settings.Global.getFloat(getContentResolver(),
                    Settings.Global.ANIMATOR_DURATION_SCALE, 1f);
            android.system.Os.setenv("DD_REDUCED_MOTION", duration == 0f ? "1" : "0", true);
        } catch (android.system.ErrnoException | RuntimeException ignored) {
            // Keep the existing process default if the setting is unavailable.
        }
        super.onCreate(state);
    }

    @Override
    protected String getMainSharedObject() {
        return "libmain.so";
    }
}

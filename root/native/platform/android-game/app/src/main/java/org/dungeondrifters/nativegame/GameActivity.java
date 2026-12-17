package org.dungeondrifters.nativegame;

import org.libsdl.app.SDLActivity;

public final class GameActivity extends SDLActivity {
    @Override
    protected String getMainSharedObject() {
        return "libmain.so";
    }
}

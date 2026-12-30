#pragma once

#include <SDL3/SDL.h>
#include <memory>
#include <string>

#include "game_client.hpp"

namespace native_ui { class Artwork; }

// SDL owns physical input, raster resources and drawing. The shared UI owns
// layout, focus, hit testing and command emission.
class PortableUiSdl {
public:
    using Json = GameClient::Json;

    PortableUiSdl(SDL_Window *window, SDL_Renderer *renderer, std::string font_dir,
                  native_ui::Artwork &artwork);
    ~PortableUiSdl();
    PortableUiSdl(const PortableUiSdl &) = delete;
    PortableUiSdl &operator=(const PortableUiSdl &) = delete;

    bool update(const Json &snapshot);
    void unmount();
    bool mounted() const;
    bool healthy() const;
    bool paint();
    bool reset_device();
    std::string event(const char *type, float x = 0, float y = 0, const char *id = "");
    void acknowledge(bool accepted);
    void acknowledge(bool accepted, const Json &result);
    SDL_FPoint window_point(float x, float y) const;
    SDL_FPoint touch_point(float x, float y) const;
    const Json &frame() const;
    const Json &input() const;
    std::string build_identity() const;
    const std::string &error() const;

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

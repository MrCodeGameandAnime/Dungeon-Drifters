#pragma once

#include "text_renderer.hpp"

#include <algorithm>
#include <string>
#include <unordered_map>

namespace native_ui {
constexpr SDL_Color ink = {22, 23, 20, 242};
constexpr SDL_Color surface = {43, 39, 32, 250};
constexpr SDL_Color raised = {57, 49, 37, 255};
constexpr SDL_Color line = {119, 99, 67, 255};
constexpr SDL_Color accent = {224, 188, 116, 255};
constexpr SDL_Color text = {244, 235, 214, 255};
constexpr SDL_Color dim = {175, 172, 155, 255};
constexpr SDL_Color parchment_ink = {63, 39, 19, 255};

inline void fill(SDL_Renderer *renderer, SDL_FRect rect, SDL_Color color) {
    if (rect.w <= 0 || rect.h <= 0) return;
    SDL_SetRenderDrawColor(renderer, color.r, color.g, color.b, color.a);
    SDL_RenderFillRect(renderer, &rect);
}

inline void panel(SDL_Renderer *renderer, SDL_FRect rect) {
    fill(renderer, rect, ink);
    fill(renderer, {rect.x, rect.y, rect.w, 3}, accent);
    fill(renderer, {rect.x, rect.y + rect.h - 1, rect.w, 1}, line);
    fill(renderer, {rect.x, rect.y, 1, rect.h}, line);
    fill(renderer, {rect.x + rect.w - 1, rect.y, 1, rect.h}, line);
}

inline void control(SDL_Renderer *renderer, TextRenderer &font, SDL_FRect rect,
                    const std::string &label, bool focused, bool enabled) {
    fill(renderer, rect, focused ? raised : surface);
    SDL_Color stroke = focused ? accent : line;
    fill(renderer, {rect.x, rect.y, rect.w, focused ? 3.0f : 1.0f}, stroke);
    fill(renderer, {rect.x, rect.y + rect.h - 1, rect.w, 1}, stroke);
    fill(renderer, {rect.x, rect.y, 1, rect.h}, stroke);
    fill(renderer, {rect.x + rect.w - 1, rect.y, 1, rect.h}, stroke);
    if (focused) fill(renderer, {rect.x + 4, rect.y + 9, 3, rect.h - 18}, accent);
    float scale = .65f;
    while (scale > .43f && font.width(label, scale) > rect.w - 26) scale -= .02f;
    const float x = std::max(rect.x + 12, rect.x + (rect.w - font.width(label, scale)) / 2);
    font.draw(label, x, rect.y + (rect.h - 48 * scale) / 2 - 2,
              scale, enabled ? text : dim);
}

class Artwork {
public:
    Artwork(SDL_Renderer *renderer, const std::string &root) : renderer_(renderer), root_(root + "/art/ui/") {}
    ~Artwork() {
        for (const auto &entry : textures_) if (entry.second) SDL_DestroyTexture(entry.second);
    }
    Artwork(const Artwork &) = delete;
    Artwork &operator=(const Artwork &) = delete;

    void reset() {
        for (const auto &entry : textures_) if (entry.second) SDL_DestroyTexture(entry.second);
        textures_.clear();
    }
    bool draw(const std::string &name, SDL_FRect bounds, bool stretch = false) {
        auto it = textures_.find(name);
        if (it == textures_.end()) {
            SDL_Surface *surface = SDL_LoadPNG((root_ + name + ".png").c_str());
            SDL_Texture *texture = surface ? SDL_CreateTextureFromSurface(renderer_, surface) : nullptr;
            if (surface) SDL_DestroySurface(surface);
            if (texture) SDL_SetTextureBlendMode(texture, SDL_BLENDMODE_BLEND);
            it = textures_.emplace(name, texture).first;
        }
        if (!it->second) return false;
        float w = 0, h = 0;
        if (!SDL_GetTextureSize(it->second, &w, &h) || w <= 0 || h <= 0) return false;
        if (!stretch) {
            const float scale = std::min(bounds.w / w, bounds.h / h);
            bounds.x += (bounds.w - w * scale) / 2;
            bounds.y += (bounds.h - h * scale) / 2;
            bounds.w = w * scale; bounds.h = h * scale;
        }
        return SDL_RenderTexture(renderer_, it->second, nullptr, &bounds);
    }
private:
    SDL_Renderer *renderer_;
    std::string root_;
    std::unordered_map<std::string, SDL_Texture *> textures_;
};
}

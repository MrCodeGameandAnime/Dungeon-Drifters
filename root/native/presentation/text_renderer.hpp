#pragma once

#include <SDL3/SDL.h>
#include <string>
#include "stb_truetype.h"

class TextRenderer {
public:
    explicit TextRenderer(SDL_Renderer *renderer) : renderer_(renderer) {}
    ~TextRenderer();
    bool load(const std::string &font);
    void draw(const std::string &text, float x, float y, float scale, SDL_Color color);
    void paragraph(const std::string &text, float x, float y, float width, float scale,
                   SDL_Color color, int max_lines);
    float width(const std::string &text, float scale) const;

private:
    SDL_Renderer *renderer_;
    SDL_Texture *atlas_ = nullptr;
    stbtt_bakedchar glyphs_[224] = {};
};

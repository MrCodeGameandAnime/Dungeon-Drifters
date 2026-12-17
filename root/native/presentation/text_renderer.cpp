#define STB_TRUETYPE_IMPLEMENTATION
#include "text_renderer.hpp"

#include <sstream>
#include <vector>

namespace {
int next_glyph(const std::string &text, size_t &i) {
    unsigned char first = static_cast<unsigned char>(text[i++]);
    unsigned int code = first;
    int extra = first < 0x80 ? 0 : first < 0xe0 ? 1 : first < 0xf0 ? 2 : 3;
    if (extra) code &= (1u << (6 - extra)) - 1;
    while (extra-- && i < text.size()) {
        unsigned char next = static_cast<unsigned char>(text[i++]);
        if ((next & 0xc0) != 0x80) return '?';
        code = (code << 6) | (next & 0x3f);
    }
    if (code == 0x2018 || code == 0x2019) return '\'';
    if (code == 0x201c || code == 0x201d) return '"';
    if (code == 0x2013 || code == 0x2014) return '-';
    if (code == 0x2026) return '.';
    return code >= 32 && code < 256 ? static_cast<int>(code) : '?';
}
}

TextRenderer::~TextRenderer() {
    if (atlas_) SDL_DestroyTexture(atlas_);
}

bool TextRenderer::load(const std::string &font) {
    size_t bytes = 0;
    auto *data = static_cast<unsigned char *>(SDL_LoadFile(font.c_str(), &bytes));
    if (!data) return false;
    constexpr int side = 1024;
    std::vector<unsigned char> alpha(side * side);
    int result = stbtt_BakeFontBitmap(data, 0, 48, alpha.data(), side, side, 32, 224, glyphs_);
    SDL_free(data);
    if (result <= 0) return false;
    std::vector<unsigned char> pixels(side * side * 4);
    for (int i = 0; i < side * side; ++i) {
        pixels[i * 4] = pixels[i * 4 + 1] = pixels[i * 4 + 2] = 255;
        pixels[i * 4 + 3] = alpha[i];
    }
    SDL_Surface *surface = SDL_CreateSurfaceFrom(side, side, SDL_PIXELFORMAT_RGBA32,
                                                  pixels.data(), side * 4);
    if (!surface) return false;
    if (atlas_) SDL_DestroyTexture(atlas_);
    atlas_ = SDL_CreateTextureFromSurface(renderer_, surface);
    SDL_DestroySurface(surface);
    if (!atlas_) return false;
    SDL_SetTextureBlendMode(atlas_, SDL_BLENDMODE_BLEND);
    return true;
}

float TextRenderer::width(const std::string &text, float scale) const {
    float result = 0;
    for (size_t i = 0; i < text.size();) {
        result += glyphs_[next_glyph(text, i) - 32].xadvance * scale;
    }
    return result;
}

void TextRenderer::draw(const std::string &text, float x, float y, float scale, SDL_Color color) {
    if (!atlas_) return;
    SDL_SetTextureColorMod(atlas_, color.r, color.g, color.b);
    SDL_SetTextureAlphaMod(atlas_, color.a);
    const float baseline = y + 40 * scale;
    for (size_t i = 0; i < text.size();) {
        const auto &g = glyphs_[next_glyph(text, i) - 32];
        SDL_FRect src = {float(g.x0), float(g.y0), float(g.x1 - g.x0), float(g.y1 - g.y0)};
        SDL_FRect dst = {x + g.xoff * scale, baseline + g.yoff * scale,
                         src.w * scale, src.h * scale};
        if (src.w > 0 && src.h > 0) SDL_RenderTexture(renderer_, atlas_, &src, &dst);
        x += g.xadvance * scale;
    }
}

void TextRenderer::paragraph(const std::string &text, float x, float y, float max_width,
                             float scale, SDL_Color color, int max_lines) {
    std::istringstream words(text);
    std::string word, line;
    int lines = 0;
    while (words >> word && lines < max_lines) {
        std::string candidate = line.empty() ? word : line + " " + word;
        if (!line.empty() && width(candidate, scale) > max_width) {
            draw(line, x, y, scale, color);
            y += 52 * scale;
            ++lines;
            line = word;
        } else {
            line = candidate;
        }
    }
    if (!line.empty() && lines < max_lines) draw(line, x, y, scale, color);
}

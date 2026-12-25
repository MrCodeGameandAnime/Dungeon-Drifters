#pragma once

#include "font_types.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <string_view>
#include <vector>

namespace dd::ui::font {

enum class Alignment { Left, Center, Right };

struct TextStyle {
    float size;
    float line_height = 0; // Logical pixels; zero uses the face's hhea metrics.
    float max_width = std::numeric_limits<float>::infinity();
    Alignment alignment = Alignment::Left;
};

struct GlyphQuad {
    const Glyph* glyph; // Atlas rectangle and lifetime are owned by the face.
    float x, y, width, height; // Logical pixels, relative to the text box.
};

struct TextExtent {
    float width = 0, height = 0;
    std::size_t lines = 0, missing = 0;
};

inline const Glyph* find_glyph(const Face& face, std::uint32_t cp) {
    std::size_t lo = 0, hi = face.glyph_count;
    while (lo < hi) {
        const auto mid = lo + (hi - lo) / 2;
        if (face.glyphs[mid].codepoint < cp) lo = mid + 1;
        else hi = mid;
    }
    return lo < face.glyph_count && face.glyphs[lo].codepoint == cp
        ? &face.glyphs[lo] : nullptr;
}

inline int kerning(const Face& face, std::uint32_t first, std::uint32_t second) {
    const auto key = (static_cast<std::uint64_t>(first) << 21) | second;
    std::size_t lo = 0, hi = face.kern_count;
    while (lo < hi) {
        const auto mid = lo + (hi - lo) / 2;
        if (face.kern[mid].key < key) lo = mid + 1;
        else hi = mid;
    }
    return lo < face.kern_count && face.kern[lo].key == key ? face.kern[lo].advance : 0;
}

namespace detail {

// Invalid UTF-8 consumes one byte and becomes a reported missing glyph.
inline std::uint32_t decode(std::string_view text, std::size_t& pos, bool& valid) {
    const auto lead = static_cast<unsigned char>(text[pos++]);
    if (lead < 0x80) return lead;
    const int count = lead >= 0xC2 && lead <= 0xDF ? 1
        : lead >= 0xE0 && lead <= 0xEF ? 2
        : lead >= 0xF0 && lead <= 0xF4 ? 3 : 0;
    if (!count || text.size() - pos < static_cast<std::size_t>(count)) {
        valid = false;
        return 0xFFFD;
    }
    std::uint32_t cp = lead & (0x7F >> (count + 1));
    for (int i = 0; i < count; ++i) {
        const auto byte = static_cast<unsigned char>(text[pos + i]);
        if ((byte & 0xC0) != 0x80) {
            valid = false;
            return 0xFFFD;
        }
        cp = (cp << 6) | (byte & 0x3F);
    }
    const std::uint32_t minimum = count == 1 ? 0x80 : count == 2 ? 0x800 : 0x10000;
    if (cp < minimum || cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF)) {
        valid = false;
        return 0xFFFD;
    }
    pos += count;
    return cp;
}

struct Token {
    const Glyph* glyph;
    bool space, newline;
};

inline float line_units(const Face& face, const std::vector<Token>& tokens,
                        std::size_t begin, std::size_t end) {
    float units = 0;
    const Glyph* previous = nullptr;
    for (auto i = begin; i < end; ++i) {
        const auto* glyph = tokens[i].glyph;
        if (previous) units += kerning(face, previous->codepoint, glyph->codepoint);
        units += glyph->advance;
        previous = glyph;
    }
    return units;
}

} // namespace detail

// Greedy word wrap, hard-breaking overlong words at UTF-8 codepoint boundaries.
// This is a simple Latin-oriented layout, not a Unicode shaping engine.
inline TextExtent layout_text(const Face& face, std::string_view text, TextStyle style,
                              std::vector<GlyphQuad>* quads = nullptr) {
    TextExtent result;
    if (quads) quads->clear();
    if (text.empty() || style.size <= 0 || !face.units_per_em || !face.raster_em) return result;

    std::vector<detail::Token> tokens;
    tokens.reserve(text.size());
    const auto* fallback = find_glyph(face, 0xFFFD);
    if (!fallback) fallback = find_glyph(face, '?');
    if (!fallback) return result;
    for (std::size_t pos = 0; pos < text.size();) {
        bool valid = true;
        auto cp = detail::decode(text, pos, valid);
        if (cp == '\r') {
            if (pos < text.size() && text[pos] == '\n') ++pos;
            cp = '\n';
        }
        if (cp == '\n') {
            tokens.push_back({nullptr, false, true});
            continue;
        }
        if (cp == '\t') cp = ' ';
        const auto* glyph = valid ? find_glyph(face, cp) : nullptr;
        if (!glyph) {
            ++result.missing;
            glyph = fallback;
        }
        tokens.push_back({glyph, cp == ' ', false});
    }

    const float scale = style.size / face.units_per_em;
    const float raster_scale = style.size / face.raster_em;
    const float natural_height = (face.ascent - face.descent + face.line_gap) * scale;
    const float line_height = style.line_height > 0 ? style.line_height : natural_height;
    const float baseline = (line_height - (face.ascent - face.descent) * scale) * 0.5f
        + face.ascent * scale;
    const float limit = std::max(0.0f, style.max_width) / scale;

    auto emit = [&](std::size_t begin, std::size_t end) {
        const float width = detail::line_units(face, tokens, begin, end) * scale;
        result.width = std::max(result.width, width);
        float x = 0;
        if (std::isfinite(style.max_width)) {
            const float spare = std::max(0.0f, style.max_width - width);
            if (style.alignment == Alignment::Center) x = spare * 0.5f;
            if (style.alignment == Alignment::Right) x = spare;
        }
        if (quads) {
            float pen = 0;
            const Glyph* previous = nullptr;
            for (auto i = begin; i < end; ++i) {
                const auto* glyph = tokens[i].glyph;
                if (previous) pen += kerning(face, previous->codepoint, glyph->codepoint);
                if (glyph->width && glyph->height) {
                    quads->push_back({glyph, x + pen * scale + glyph->offset_x * raster_scale,
                        result.lines * line_height + baseline + glyph->offset_y * raster_scale,
                        glyph->width * raster_scale, glyph->height * raster_scale});
                }
                pen += glyph->advance;
                previous = glyph;
            }
        }
        ++result.lines;
    };

    for (std::size_t paragraph = 0;;) {
        auto end = paragraph;
        while (end < tokens.size() && !tokens[end].newline) ++end;
        if (paragraph == end) emit(paragraph, end);
        for (auto start = paragraph; start < end;) {
            float units = 0;
            std::size_t i = start, last_space = end;
            const Glyph* previous = nullptr;
            for (; i < end; ++i) {
                const auto* glyph = tokens[i].glyph;
                const float next = units + glyph->advance
                    + (previous ? kerning(face, previous->codepoint, glyph->codepoint) : 0);
                if (next > limit && i > start) break;
                if (tokens[i].space) last_space = i;
                units = next;
                previous = glyph;
            }
            if (i == end) {
                emit(start, end);
                break;
            }
            auto line_end = last_space != end ? last_space : i;
            if (line_end == start) line_end = i;
            while (line_end > start && tokens[line_end - 1].space) --line_end;
            emit(start, line_end);
            start = last_space != end && last_space > start ? last_space + 1 : i;
            while (start < end && tokens[start].space) ++start;
        }
        if (end == tokens.size()) break;
        paragraph = end + 1;
    }
    result.height = result.lines * line_height;
    return result;
}

inline TextExtent measure_text(const Face& face, std::string_view text, TextStyle style) {
    return layout_text(face, text, style);
}

} // namespace dd::ui::font

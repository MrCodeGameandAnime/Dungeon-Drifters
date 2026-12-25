#ifndef DD_UI_FONT_LAYOUT_HPP
#define DD_UI_FONT_LAYOUT_HPP

#include "fonts/font_metrics.h"
#include "fonts/text_layout.h"

#include <algorithm>
#include <limits>
#include <string>
#include <vector>

namespace dd_ui_core {

enum class Face { Sans, Serif };

inline const dd::ui::font::Face& font_face(Face face, int weight) {
    using namespace dd::ui::font;
    if (face == Face::Serif) return weight >= 700 ? gelasio_bold : gelasio_regular;
    return weight >= 700 ? noto_sans_bold : noto_sans_regular;
}

struct TextBlock {
    std::string text;
    Face face = Face::Sans;
    int weight = 400;
    double size = 0, line_height = 0, width = 0;
    dd::ui::font::TextExtent extent;
    std::vector<dd::ui::font::GlyphQuad> quads;
};

inline TextBlock layout_text(std::string text, double size, Face face, int weight,
                             double line_height, double width,
                             dd::ui::font::Alignment alignment = dd::ui::font::Alignment::Left) {
    TextBlock block;
    block.text = std::move(text);
    block.face = face;
    block.weight = weight;
    block.size = size;
    block.line_height = line_height;
    block.width = width;
    const dd::ui::font::TextStyle style{static_cast<float>(size),
        static_cast<float>(line_height), static_cast<float>(width), alignment};
    block.extent = dd::ui::font::layout_text(font_face(face, weight), block.text, style,
                                             &block.quads);
    return block;
}

inline double baseline(double top, double line_height, double size, Face family, int weight) {
    const auto& face = font_face(family, weight);
    const double unit = size / face.units_per_em;
    return top + (line_height - (face.ascent - face.descent) * unit) / 2 +
           face.ascent * unit;
}

// Truncate only when a constrained button cannot show all of its lines.
// Wrapping and measurement remain in the font layout implementation.
inline TextBlock fit_lines(TextBlock block, size_t max_lines) {
    if (block.extent.lines <= max_lines || max_lines == 0) return block;
    const std::string original = block.text;
    std::vector<size_t> boundaries{0};
    for (size_t i = 1; i <= original.size(); ++i)
        if (i == original.size() || (static_cast<unsigned char>(original[i]) & 0xc0) != 0x80)
            boundaries.push_back(i);
    size_t low = 0, high = boundaries.size();
    TextBlock best = layout_text("...", block.size, block.face, block.weight,
        block.line_height, block.width, dd::ui::font::Alignment::Center);
    while (low < high) {
        const size_t mid = low + (high - low) / 2;
        auto candidate = layout_text(original.substr(0, boundaries[mid]) + "...",
            block.size, block.face, block.weight, block.line_height, block.width,
            dd::ui::font::Alignment::Center);
        if (candidate.extent.lines <= max_lines) {
            best = std::move(candidate);
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    return best;
}

}  // namespace dd_ui_core

#endif

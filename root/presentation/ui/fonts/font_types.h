#pragma once

#include <cstddef>
#include <cstdint>

namespace dd::ui::font {

// Stable IDs for the UI frame wire contract. Never serialize a Glyph pointer.
enum class FaceId : std::uint32_t {
    gelasio_regular = 0,
    gelasio_bold = 1,
    noto_sans_regular = 2,
    noto_sans_bold = 3
};

// Advances and kerning are font units; bitmap offsets are pixels at raster_em.
struct Glyph {
    std::uint32_t codepoint;
    std::int16_t advance, offset_x, offset_y;
    std::uint16_t x, y, width, height;
};

struct KernPair {
    std::uint64_t key;
    std::int16_t advance;
};

struct Face {
    FaceId id;
    const char* name;
    const char* atlas;
    std::uint16_t units_per_em, raster_em, atlas_width, atlas_height;
    std::int16_t ascent, descent, line_gap;
    const Glyph* glyphs;
    std::size_t glyph_count;
    const KernPair* kern;
    std::size_t kern_count;
};

} // namespace dd::ui::font

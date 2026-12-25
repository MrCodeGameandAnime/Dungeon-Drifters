#include "font_metrics.h"
#include "text_layout.h"

#include <cassert>
#include <cmath>
#include <cstdint>
#include <vector>

using namespace dd::ui::font;

int main() {
    for (std::uint32_t id = 0; id < 4; ++id) {
        const auto* face = face_for(static_cast<FaceId>(id));
        assert(face && static_cast<std::uint32_t>(face->id) == id);
        assert(face->units_per_em && face->raster_em);
        for (std::size_t i = 0; i < face->glyph_count; ++i) {
            const auto& glyph = face->glyphs[i];
            assert(!i || face->glyphs[i - 1].codepoint < glyph.codepoint);
            assert(glyph.x + glyph.width <= face->atlas_width);
            assert(glyph.y + glyph.height <= face->atlas_height);
        }
        for (std::size_t i = 1; i < face->kern_count; ++i)
            assert(face->kern[i - 1].key < face->kern[i].key);
        assert(find_glyph(*face, 'A') && find_glyph(*face, 0xE9));
    }
    assert(!face_for(static_cast<FaceId>(99)));

    const auto& face = noto_sans_regular;
    const TextStyle base{15.2f, 22.8f};
    const auto a = measure_text(face, "A", base);
    const auto v = measure_text(face, "V", base);
    const auto av = measure_text(face, "AV", base);
    assert(kerning(face, 'A', 'V') < 0);
    assert(av.width < a.width + v.width);
    const auto word = measure_text(face, "hello", base);
    TextStyle narrow{15.2f, 22.8f, word.width + 0.1f};
    const auto wrapped = measure_text(face, "hello world", narrow);
    assert(wrapped.lines >= 2 && wrapped.height > base.line_height);
    assert(measure_text(face, "a\r\nb", base).lines == 2);
    assert(measure_text(face, "\xC3\xA9", base).missing == 0);
    assert(measure_text(face, "\xF0\x9F\x98\x80", base).missing == 1);
    assert(measure_text(face, "\xC0", base).missing == 1);

    std::vector<GlyphQuad> left, center;
    layout_text(face, "Map", {15.2f, 22.8f, 100.0f, Alignment::Left}, &left);
    layout_text(face, "Map", {15.2f, 22.8f, 100.0f, Alignment::Center}, &center);
    assert(!left.empty() && left.size() == center.size());
    assert(center[0].x > left[0].x && std::abs(center[0].y - left[0].y) < 0.001f);
}

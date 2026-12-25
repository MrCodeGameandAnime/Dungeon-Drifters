# Portable UI fonts

U1 uses Gelasio Bold for the Woodland command labels and disclosure summary,
and Noto Sans Regular for contextual copy. The captured Windows reference
resolved to Georgia Bold and Segoe UI Regular respectively. These are licensed
substitutes, not those fonts or pixel-identical reproductions. Gelasio's author
describes it as metrics-compatible with Georgia; this does not guarantee
identical glyphs, kerning, line boxes, or wrapping. Noto Sans is a neutral sans
substitute, not a Segoe UI metric match. Compare against the approved reference
at both U1 sizes before visual acceptance.

## Provenance and rights

The two .ttf files are unmodified Google Fonts source files from commit
ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9:

- [Gelasio](https://github.com/google/fonts/tree/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl/gelasio)
- [Noto Sans](https://github.com/google/fonts/tree/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl/notosans)

Both upstream directories provide SIL Open Font License 1.1. The original
copyright notices and licenses are bundled as OFL-Gelasio.txt and
OFL-NotoSans.txt; ship them with any distribution of the fonts or atlases.
OFL permits bundling and redistribution subject to its conditions, including
retaining the notice/license and not selling the font software by itself.
No Windows font files are redistributed. Source, license, atlas, and generated
metrics SHA-256 values are in font_manifest.json.

## Shared layout and frame

Include font_metrics.h and text_layout.h in the shared C++ UI evaluator.
face_for(FaceId) returns a static face or null for an invalid ID.
layout_text decodes UTF-8, uses font-unit advances and Latin kerning, wraps
at spaces (hard-breaking overlong words), aligns within max_width, and emits
logical-pixel glyph quads. measure_text uses the same path. Set the explicit
reference line height in logical pixels; the default uses the face's hhea
metrics. Set font size and line height from shared UI policy, not from the
painter. Baselines are centered in the line box.

The current JSON frame uses a text item's atlas filename plus glyphs with src
and rect arrays in [x, y, w, h] order. src may be fractional after clipping; rect
is in logical pixels. Both painters must use the same shape. GlyphQuad::glyph
is an internal pointer: copy its atlas rectangle, never send the pointer to
WASM or native painters. The frame owns its serialized values until the next
UI mutation. Text semantics stay in the shared semantic tree, not in the glyph
list. For a future binary ABI, FaceId is stable: 0 Gelasio Regular, 1 Gelasio
Bold, 2 Noto Sans Regular, 3 Noto Sans Bold.

Each face names a white, straight-alpha RGBA PNG. Upload/cache it once and
tint by the draw color; sample the integer source rectangle into the logical
destination rectangle. Canvas can cache tinted atlas pages using source-in;
SDL can use texture color/alpha modulation and alpha blending. Use linear
filtering, preserve draw order and clips, and apply device scale once at the
surface boundary. Do not ask Canvas or SDL to remeasure, wrap, or choose a
platform font. Validate actual raster appearance at 1x and high DPI.

The repertoire covers printable ASCII, much of Latin-1/Latin Extended-A,
common punctuation and selected symbols where present in each face. Missing
characters are counted in TextExtent::missing and use U+FFFD or ? when the
face lacks U+FFFD. The helper does not perform complex shaping, combining
mark placement, bidirectional layout, ligatures, or full Unicode line breaking.
Do not silently accept missing glyphs for newly supported languages or names;
extend the shared shaping/coverage contract before claiming support.

## Regeneration

Run in an isolated Python environment with fonttools==4.55.3 and
Pillow==10.4.0 built with FreeType 2.13.2:

~~~text
python generate.py
python generate.py --check
~~~

The generator instances the source fonts in memory, extracts advances and
applicable Latin GPOS pairs, and rasterizes 32-pixel em atlases. It rejects
contextual kerning that could apply to the repertoire instead of silently
discarding it. The shipped outputs were generated with Python 3.8.5 on Windows;
FreeType and PNG/zlib build differences can change atlas bytes. Use the
manifest hashes to bind packaged outputs, and investigate any --check drift.
The checked-in atlases do not require Python or font libraries at runtime.

With a C++17 compiler, run the bounded layout checks:

~~~text
clang++ -std=c++17 -Wall -Wextra -Werror verify_layout.cpp -o <temporary-executable>
~~~

Run the executable after compiling. Cross-painter screenshot, zoom and
reference comparisons remain part of U1 integration qualification.

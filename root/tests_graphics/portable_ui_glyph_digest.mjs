import {createHash} from "node:crypto";

// Match the native witness encoding: ordered text-run index, atlas, and every
// source/destination rectangle as little-endian IEEE-754 binary64 values.
export function glyphGeometry(draw) {
  const hash = createHash("sha256").update("DD_UI_GLYPHS_V1", "ascii");
  let runs = 0, glyphs = 0;
  const u32 = value => {
    if (!Number.isSafeInteger(value) || value < 0 || value > 0xffffffff)
      throw Error("Invalid glyph geometry length");
    const bytes = Buffer.allocUnsafe(4);
    bytes.writeUInt32LE(value);
    hash.update(bytes);
  };
  for (const [index, op] of draw.entries()) {
    if (op.type !== "text") continue;
    if (typeof op.atlas !== "string" || !Array.isArray(op.glyphs))
      throw Error("Text run is missing glyph geometry");
    const atlas = Buffer.from(op.atlas, "utf8");
    u32(index); u32(atlas.length); hash.update(atlas); u32(op.glyphs.length);
    ++runs; glyphs += op.glyphs.length;
    for (const glyph of op.glyphs) {
      const bytes = Buffer.allocUnsafe(64);
      let offset = 0;
      for (const rect of [glyph.src, glyph.rect]) {
        if (!Array.isArray(rect) || rect.length !== 4) throw Error("Invalid glyph rectangle");
        for (const value of rect) {
          if (!Number.isFinite(value)) throw Error("Invalid glyph coordinate");
          bytes.writeDoubleLE(value === 0 ? 0 : value, offset);
          offset += 8;
        }
      }
      hash.update(bytes);
    }
  }
  return {sha256:hash.digest("hex"), runs, glyphs};
}

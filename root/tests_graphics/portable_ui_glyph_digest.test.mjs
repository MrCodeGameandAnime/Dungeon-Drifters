import assert from "node:assert/strict";
import test from "node:test";
import {glyphGeometry} from "./portable_ui_glyph_digest.mjs";

const fixture = () => [{type:"fill"},
  {type:"text", atlas:"font.png", glyphs:[{src:[1, 2, 3, 4], rect:[0, -0, 5.25, 6]}]},
  {type:"text", atlas:"alt.png", glyphs:[]}];

test("glyph witness encoding is stable and normalizes negative zero", () => {
  const draw = fixture();
  assert.deepEqual(glyphGeometry(draw), {
    sha256:"2a49bf8af930666429773e4188781fdbe6aadece9dd6516376344a41c92216b1", runs:2, glyphs:1,
  });
  draw[1].glyphs[0].rect[1] = 0;
  assert.deepEqual(glyphGeometry(draw), glyphGeometry(fixture()));
});

test("every source and destination coordinate, atlas, and ordering affect the digest", () => {
  const original = glyphGeometry(fixture()).sha256;
  for (const field of ["src", "rect"]) for (let i = 0; i < 4; ++i) {
    const draw = fixture();
    draw[1].glyphs[0][field][i] += 0.000001;
    assert.notEqual(glyphGeometry(draw).sha256, original, `${field}[${i}]`);
  }
  const atlas = fixture(); atlas[1].atlas = "other.png";
  const order = fixture(); order.reverse();
  const position = fixture(); position.unshift({type:"fill"});
  for (const draw of [atlas, order, position]) assert.notEqual(glyphGeometry(draw).sha256, original);
  const two = fixture(); two[1].glyphs.push({src:[8, 7, 6, 5], rect:[4, 3, 2, 1]});
  const before = glyphGeometry(two).sha256;
  two[1].glyphs.reverse();
  assert.notEqual(glyphGeometry(two).sha256, before);
});

test("missing or invalid glyph geometry fails closed", () => {
  for (const glyphs of [undefined, null, [{src:[1, 2, 3], rect:[0, 0, 1, 1]}],
    [{src:[1, 2, 3, 4], rect:[0, 0, Infinity, 1]}]]) {
    assert.throws(() => glyphGeometry([{type:"text", atlas:"font.png", glyphs}]));
  }
  assert.throws(() => glyphGeometry([{type:"text", glyphs:[]}]));
});

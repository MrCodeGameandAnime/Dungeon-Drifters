import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFile, writeFile} from "node:fs/promises";
import path from "node:path";

const [directory, output, nativeBinary, ...flags] = process.argv.slice(2);
assert.ok(directory && output && nativeBinary,
  "Usage: node portable_ui_compare.mjs <witness-dir> <summary.json> <restored-native-exe> [--baseline-only]");
assert.ok(flags.length === 0 || (flags.length === 1 && flags[0] === "--baseline-only"));
const labels = flags.length ? ["baseline"] : ["baseline", "style", "layout", "composition", "visibility", "disclosure"];
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const read = async name => {
  const bytes = await readFile(path.join(directory, name));
  return {value:JSON.parse(bytes), sha256:hash(bytes)};
};
const compareGlyphs = (native, browser, label) => {
  const geometry = browser.glyphGeometry;
  assert.ok(geometry && native.glyph_geometry, `${label}: missing glyph geometry witness`);
  assert.match(geometry.sha256, /^[0-9a-f]{64}$/, `${label}: invalid glyph digest`);
  const text = browser.draw.filter(op => op.type === "text");
  assert.ok(text.length > 0, `${label}: no text runs`);
  for (const op of text) assert.ok(Number.isSafeInteger(op.glyphCount) && op.glyphCount >= 0);
  assert.equal(geometry.runs, text.length, `${label}: text run count`);
  assert.equal(geometry.glyphs, text.reduce((sum, op) => sum + op.glyphCount, 0), `${label}: glyph count`);
  assert.ok(geometry.glyphs > 0, `${label}: no positioned glyphs`);
  assert.deepEqual(native.glyph_geometry, geometry, `${label}: complete glyph geometry`);
};
const rows = [];
for (const label of labels) {
  const native = await read(`native-${label}/native-ui-trace.json`);
  const browser = await read(`${label}-browser.json`);
  const n = native.value, b = browser.value;
  const initial = n.steps.find(s => s.step === "baseline" && s.width === 1280);
  const tab = n.steps.find(s => s.step === "tab" && s.width === 1280);
  const notice = n.steps.find(s => s.step === "notice-only" && s.width === 1280);
  const disclosure = n.steps.find(s => s.step === "disclosure" && s.width === 1280);
  const web = b.results.find(r => r.viewport[0] === 1280);
  assert.ok(initial && tab && notice && disclosure && web);
  assert.equal(n.identity_sha256, web.shared.identity.identitySha256);
  assert.ok(web.wasm.some(w => w.sha256 === web.shared.identity.wasmSha256));
  assert.equal(initial.missing_glyphs, 0);
  assert.equal(web.shared.missingGlyphs, 0);
  assert.equal(initial.focus, web.shared.focus, `${label}: captured focus`);
  assert.deepEqual(initial.nodes, web.shared.nodes, `${label}: node geometry/semantics`);
  const draw = web.shared.draw.map(({glyphCount, ...primitive}) => primitive);
  assert.deepEqual(initial.draw, draw, `${label}: drawing primitives`);
  compareGlyphs(initial, web.shared, label);
  assert.deepEqual(web.focusOrder, initial.nodes.filter(n => n.enabled).map(n => n.id));
  assert.equal(tab.focus, web.focusOrder[0], `${label}: initial native focus`);
  assert.equal(n.steps.find(s => s.step === "map" && s.width === 1280).screen, "map");
  assert.equal(n.steps.find(s => s.step === "returned" && s.width === 1280).focus, "option:map");
  assert.equal(n.steps.find(s => s.step === "options" && s.width === 1280).screen, "options");
  assert.equal(n.steps.find(s => s.step === "options-returned" && s.width === 1280).focus, "option:options");
  const toggle = initial.nodes.find(node => node.role === "disclosure");
  const toggled = disclosure.nodes.find(node => node.role === "disclosure");
  assert.notEqual(toggle.expanded, toggled.expanded);
  const row = {label, sharedIdentity:n.identity_sha256, wasmSha256:web.shared.identity.wasmSha256,
    nativeTraceSha256:native.sha256, browserTraceSha256:browser.sha256,
    drawSha256:hash(JSON.stringify(draw)), glyphGeometry:initial.glyph_geometry,
    draw, nodes:initial.nodes, focusOrder:web.focusOrder,
    nativeInteraction:n.steps.filter(s => s.width === 1280).map(({step, screen, focus, dispatch_count, last_command}) =>
      ({step, screen, focus, dispatch_count, last_command})),
    browserSubmissions:web.submissions, browserPerformance:web.performanceSanity,
    runtimeIdentity:b.runtimeIdentity,
    noticeDisclosure:notice.nodes.some(node => node.role === "disclosure"),
    disclosureInitiallyExpanded:toggle.expanded, disclosureAfterActivation:toggled.expanded,
    referenceMaxGeometryError:Math.max(...web.referenceDeltas.map(d => d.maxError))};
  if (label === "baseline") {
    assert.ok(row.referenceMaxGeometryError <= 1);
    assert.equal(row.noticeDisclosure, true);
    assert.equal(toggle.expanded, true);
    const smallNative = n.steps.find(s => s.step === "baseline" && s.width === 800);
    const smallWeb = b.results.find(r => r.viewport[0] === 800);
    assert.ok(smallNative && smallWeb);
    assert.equal(smallNative.focus, smallWeb.shared.focus, "800x450 captured focus");
    const matched = smallWeb.matchedNative;
    assert.ok(matched, "Missing matched logical viewport witness");
    assert.deepEqual(matched.viewport, [smallNative.snapshot.width, smallNative.snapshot.height,
      smallNative.snapshot.scale]);
    assert.deepEqual(smallNative.nodes, matched.nodes, "matched viewport node geometry/semantics");
    assert.deepEqual(smallNative.draw, matched.draw.map(({glyphCount, ...op}) => op),
      "matched viewport drawing primitives");
    compareGlyphs(smallNative, matched, "matched viewport");
    const semantics = nodes => nodes.map(({rect, ...node}) => node);
    assert.deepEqual(semantics(smallNative.nodes), semantics(smallWeb.shared.nodes),
      "800x450 live host semantics");
    row.matchedLogicalViewport = matched.viewport;
    row.smallViewportReferenceMaxError = Math.max(...smallWeb.referenceDeltas.map(d => d.maxError));
    assert.ok(row.smallViewportReferenceMaxError <= 1);
    row.nativePerformance = (await read("native-baseline/native-ui-performance.json")).value;
  } else {
    const base = rows[0];
    assert.notEqual(row.sharedIdentity, base.sharedIdentity, `${label}: stale shared build`);
    if (label === "style") {
      assert.deepEqual(row.nodes, base.nodes);
      assert.ok(draw.some(p => p.type === "stroke" && p.color === "#D48457B0"));
    }
    if (label === "layout") {
      row.insetDelta = row.nodes[0].rect[0] - base.nodes[0].rect[0];
      assert.ok(Math.abs(row.insetDelta - 12) <= 1 / 64, "Layout delta exceeds quantization");
    }
    if (label === "composition") {
      assert.equal(row.nodes[0].id, "option:options");
      assert.equal(row.focusOrder[0], "option:options");
    }
    if (label === "visibility") {
      assert.equal(row.noticeDisclosure, false);
      assert.equal(web.noticeFixture.nodes.some(n => n.role === "disclosure"), false);
    }
    if (label === "disclosure") assert.equal(toggle.expanded, false);
  }
  rows.push(row);
}
const binary = await readFile(nativeBinary);
await writeFile(output, JSON.stringify({schema:1, result:"PASS",
  restoredNative:{sha256:hash(binary), bytes:binary.length}, witnesses:rows}, null, 2) + "\n");
console.log(`DD_UI|CROSS_HOST|PASS|${rows.length}`);

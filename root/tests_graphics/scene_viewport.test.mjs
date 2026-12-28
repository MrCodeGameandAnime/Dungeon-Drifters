import test from "node:test";
import assert from "node:assert/strict";
import {sceneViewport, sceneBleed} from "../web/play/woodland/projection.mjs";

test("scene projection retains authored geometry at supported aspect ratios", () => {
  for (const [width, height] of [[1920,1080], [1920,1200], [2048,922]]) {
    const view = sceneViewport(width,height);
    assert.ok(Math.abs(view.width / view.height - 16 / 9) < 1e-12);
    assert.ok(Math.abs(view.left * 2 + view.width - width) < 1e-9);
    assert.ok(Math.abs(view.top * 2 + view.height - height) < 1e-9);
    const bleed = sceneBleed(view);
    assert.equal(bleed, Math.max(0, view.left / view.scale));
  }
  assert.equal(sceneBleed(sceneViewport(1920,1080)), 0);
  assert.ok(sceneBleed(sceneViewport(2048,922)) > 200);
});

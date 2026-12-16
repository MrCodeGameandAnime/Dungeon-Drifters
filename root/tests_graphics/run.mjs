import {spawnSync} from "node:child_process";
import {mkdir} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";

const url = process.argv[2];
if (!url) throw new Error("Usage: npm test -- <built-site-url> [evidence-directory]");

const suite = fileURLToPath(new URL(".", import.meta.url));
const root = path.resolve(suite, "..");
const evidence = path.resolve(process.argv[3] ?? path.join(suite, "artifacts"));
await mkdir(evidence, {recursive: true});

const checks = [
  ["Production presentation entry", ["production_entry_smoke.mjs", url]],
  ["Responsive graphical viewport", ["responsive_viewport.mjs", url, path.join(evidence, "responsive")]],
  ["Graphical startup transitions", ["presentation_startup.mjs", url, path.join(evidence, "startup")]],
  ["Overworld prototype", ["overworld_smoke.mjs", url, path.join(evidence, "overworld")]],
  ["Animation transition pixels", ["transition_pixels.mjs", url, path.join(evidence, "transitions")]],
  ["Woodland Road preview", ["woodland_smoke.mjs", url, path.join(evidence, "woodland")]],
  ["Dungeon Approach journey", ["approach_smoke.mjs", url, path.join(evidence, "approach")]],
  ["Issue #38 standalone route-location rendering", ["issue38_location_smoke.mjs", url, path.join(evidence, "issue38")]],
  ["Presentation projections and movement", ["--test", "projection.test.mjs", "movement.test.mjs"]],
  ["G1 mock resources", ["qualification/mock-model-check.cjs", root]],
  ["G1 battlefield composition", ["qualification/composition.cjs", root, path.join(evidence, "composition")]],
  ["G1 interaction and animation", ["qualification/capture-interaction.cjs", root, path.join(evidence, "interaction")]],
  ["G1 interrupted remounts", ["qualification/retention.cjs", root, path.join(evidence, "retention")]],
  ["G1 DOM diagnostics", ["qualification/dom-diagnostics.cjs", root, path.join(evidence, "dom")]],
  ["G1 responsive and performance qualification", ["qualification/benchmark.cjs", root, path.join(evidence, "benchmark")]],
];

for (const [name, args] of checks) {
  console.log(`\n=== ${name} ===`);
  const {status, signal, error} = spawnSync(process.execPath, args, {cwd: suite, stdio: "inherit"});
  if (status !== 0) {
    console.error(`${name} failed`, error ?? signal ?? `exit ${status}`);
    process.exitCode = 1;
  }
}

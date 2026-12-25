import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {execFileSync} from "node:child_process";
import {mkdir, readFile, writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";

const root = fileURLToPath(new URL("../../", import.meta.url));
const source = "root/presentation/ui/dd_ui.cpp";
const backends = ["root/native/presentation/portable_ui_sdl.cpp", "root/native/presentation/portable_ui_sdl.hpp",
  "root/native/presentation/game_main.cpp", "root/web/play/woodland/portable_ui.mjs",
  "root/web/play/woodland/portable_ui_surface.mjs", "root/web/play/woodland/woodland.css", "root/web/play/js/pyd4.js",
  "root/web/play/js/pyd4_overworld_renderer.js"];
const variants = [
  ["style", 'constexpr const char* kContextBorder = "#746247FF";',
    'constexpr const char* kContextBorder = "#D48457B0";'],
  ["layout", "constexpr double kRailInsetExtra = 0;", "constexpr double kRailInsetExtra = 12;"],
  ["composition", "constexpr bool kOptionsLeading = false;", "constexpr bool kOptionsLeading = true;"],
  ["visibility", "constexpr bool kShowNoticeOnly = true;", "constexpr bool kShowNoticeOnly = false;"],
  ["disclosure", "constexpr bool kDisclosureInitiallyExpanded = true;", "constexpr bool kDisclosureInitiallyExpanded = false;"],
];
const [operation, outArg, variant] = process.argv.slice(2);
assert.ok(["create", "apply", "restore"].includes(operation) && outArg,
  "Usage: node portable_ui_mutations.mjs create|apply|restore <evidence-dir> [variant]");
const out = path.resolve(outArg);
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const fileHash = async name => hash(await readFile(path.join(root, name)));
const git = (...args) => execFileSync("git", args, {cwd:root, encoding:"utf8"});
const manifestPath = path.join(out, "manifest.json");

function makePatch(original, before, after) {
  const lines = original.split("\n");
  const index = lines.findIndex(line => line.replace(/\r$/, "") === before);
  assert.ok(index >= 0 && lines.filter(line => line.replace(/\r$/, "") === before).length === 1,
    `Expected one shared source line: ${before}`);
  const start = Math.max(0, index - 3), end = Math.min(lines.length, index + 4);
  const hunk = lines.slice(start, end).flatMap((line, i) => {
    line = line.replace(/\r$/, "");
    return start + i === index ? [`-${line}`, `+${after}`] : [` ${line}`];
  }).join("\n");
  return `diff --git a/${source} b/${source}\n--- a/${source}\n+++ b/${source}\n` +
    `@@ -${start + 1},${end - start} +${start + 1},${end - start} @@\n${hunk}\n`;
}

if (operation === "create") {
  await mkdir(out, {recursive:true});
  const original = await readFile(path.join(root, source), "utf8");
  const backendHashes = Object.fromEntries(await Promise.all(backends.map(async name => [name, await fileHash(name)])));
  const records = {};
  for (const [name, before, after] of variants) {
    const patch = makePatch(original, before, after);
    await writeFile(path.join(out, `${name}.patch`), patch);
    records[name] = {patch:hash(patch), source:hash(original.replace(before, after))};
  }
  await writeFile(manifestPath, JSON.stringify({schema:1, source, baseline:hash(original), backendHashes, records}, null, 2) + "\n");
} else {
  const manifest = JSON.parse(await readFile(manifestPath, "utf8"));
  const record = manifest.records[variant];
  assert.ok(record && manifest.source === source, "Unknown mutation");
  for (const [name, expected] of Object.entries(manifest.backendHashes))
    assert.equal(await fileHash(name), expected, `Backend changed: ${name}`);
  const patch = path.join(out, `${variant}.patch`);
  assert.equal(hash(await readFile(patch)), record.patch, "Patch identity changed");
  assert.equal(await fileHash(source), operation === "apply" ? manifest.baseline : record.source,
    "Shared source is not at the expected revision");
  const flags = operation === "restore" ? ["--reverse"] : [];
  git("apply", "--check", ...flags, patch);
  git("apply", ...flags, patch);
  assert.equal(await fileHash(source), operation === "apply" ? record.source : manifest.baseline,
    "Unexpected shared source after patch");
}

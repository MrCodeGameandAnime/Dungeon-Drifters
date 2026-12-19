// Test-only browser decode attribution. Assets are served locally without caching.
import {createServer} from "node:http";
import {readFile, writeFile} from "node:fs/promises";
import {createHash} from "node:crypto";
import path from "node:path";
import {chromium} from "playwright";

const [artArg, keysArg, outArg, samplesArg] = process.argv.slice(2);
const samples = Number(samplesArg);
if (!artArg || !keysArg || !outArg || !Number.isSafeInteger(samples) || samples < 3) {
  throw Error("Usage: r2_asset_probe <art> <keys.json> <new-output.json> <samples>=3+");
}
const art = path.resolve(artArg);
const catalog = JSON.parse(await readFile(path.join(art, "catalog.json"), "utf8"));
const keys = JSON.parse(await readFile(keysArg, "utf8"));
const files = keys.map(key => {
  const file = path.resolve(art, catalog.clips[key].path);
  const relative = path.relative(art, file);
  if (relative.startsWith("..") || path.isAbsolute(relative)) throw Error("Invalid asset path");
  return file;
});
const hashes = [];
for (const file of files) {
  hashes.push(createHash("sha256").update(await readFile(file)).digest("hex"));
}
const server = createServer(async (req, res) => {
  try {
    if (req.url === "/") {
      res.writeHead(200, {"Content-Type": "text/html", "Cache-Control": "no-store"});
      res.end("<!doctype html><title>R2 asset probe</title>");
      return;
    }
    const match = /^\/asset\/(\d+)$/.exec(req.url ?? "");
    if (!match || !files[Number(match[1])]) throw Error("Unknown asset");
    const bytes = await readFile(files[Number(match[1])]);
    res.writeHead(200, {"Content-Type": "image/png", "Cache-Control": "no-store"});
    res.end(bytes);
  } catch {
    res.writeHead(404);
    res.end();
  }
});
await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
const url = "http://127.0.0.1:" + server.address().port;
let browser;
try {
  browser = await chromium.launch({executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH});
  const rows = Object.fromEntries(keys.map(key => [key, []]));
  for (let sample = 0; sample < samples; sample++) {
    const context = await browser.newContext();
    try {
      const page = await context.newPage();
      await page.goto(url);
      const order = Array.from(keys.keys());
      if (sample % 2) order.reverse();
      const result = await page.evaluate(async indices => {
        const observations = [];
        for (const index of indices) {
          const start = performance.now();
          const response = await fetch("/asset/" + index, {cache: "no-store"});
          if (!response.ok) throw Error("Asset fetch failed: " + index);
          const bytes = await response.arrayBuffer();
          const fetched = performance.now();
          const objectUrl = URL.createObjectURL(new Blob([bytes], {type: "image/png"}));
          const image = new Image();
          try {
            image.src = objectUrl;
            await image.decode();
            observations.push({
              index, bytes: bytes.byteLength, width: image.naturalWidth, height: image.naturalHeight,
              fetch_ms: fetched - start, decode_ms: performance.now() - fetched,
            });
          } finally {
            image.removeAttribute("src");
            URL.revokeObjectURL(objectUrl);
          }
        }
        return observations;
      }, order);
      for (const row of result) {
        const {index, ...values} = row;
        rows[keys[index]].push({...values, sha256: hashes[index]});
      }
    } finally {
      await context.close();
    }
  }
  await writeFile(outArg, JSON.stringify({
    schema: 1, browser: browser.version(), samples, rows,
    method: "Fresh contexts in one browser process; local no-store fetch, Blob-backed HTMLImageElement.decode",
  }) + "\n", {flag: "wx"});
  console.log("DD_R2|BROWSER_ASSETS|PASS|" + keys.length);
} finally {
  await browser?.close();
  await new Promise(resolve => server.close(resolve));
}

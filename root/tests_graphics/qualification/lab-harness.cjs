const fs = require("node:fs/promises");
const http = require("node:http");
const path = require("node:path");
const { chromium } = require(process.env.DD_PLAYWRIGHT_MODULE || "playwright");

const entry = "/web/play/graphics-lab/";
const types = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".png": "image/png",
};

function labHarness(script, { cacheArtwork = true } = {}) {
  const root = path.resolve(process.argv[2] || path.join(__dirname, "../.."));
  const evidence = path.resolve(process.argv[3] ||
    path.join(__dirname, "../artifacts", path.basename(script, ".cjs")));
  const server = http.createServer(async (request, response) => {
    try {
      const pathname = decodeURIComponent(new URL(request.url, "http://127.0.0.1").pathname);
      const file = path.resolve(root, "." + pathname, ...(pathname.endsWith("/") ? ["index.html"] : []));
      const relative = path.relative(root, file);
      const mime = types[path.extname(file)];
      if (relative.startsWith("..") || path.isAbsolute(relative) || !mime) {
        response.writeHead(404).end();
        return;
      }
      const body = await fs.readFile(file);
      const cache = cacheArtwork && mime === "image/png" ? "public, max-age=3600" : "no-store";
      response.writeHead(200, {"Content-Type": mime, "Content-Length": body.length, "Cache-Control": cache});
      response.end(body);
    } catch {
      response.writeHead(404).end();
    }
  });
  const launch = () => chromium.launch({
    executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH || process.env.DD_BROWSER_EXE || undefined,
  });
  return { evidence, entry, server, launch };
}

async function captureFailure(browser, evidence) {
  const pages = browser?.contexts().flatMap(context => context.pages()) ?? [];
  await Promise.allSettled(pages.map((page, index) => page.screenshot({
    path: path.join(evidence, `failure-${index + 1}.png`), timeout: 5000,
  })));
}

module.exports = { labHarness, captureFailure };

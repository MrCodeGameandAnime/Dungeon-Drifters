import {createReadStream} from "node:fs";
import {readFile, stat} from "node:fs/promises";
import {createServer} from "node:http";
import {spawn} from "node:child_process";
import path from "node:path";
import {fileURLToPath} from "node:url";

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), "site");
const types = {".html":"text/html", ".js":"text/javascript", ".mjs":"text/javascript",
  ".css":"text/css", ".json":"application/json", ".wasm":"application/wasm",
  ".png":"image/png", ".webp":"image/webp", ".m4a":"audio/mp4", ".wav":"audio/wav",
  ".zip":"application/zip", ".py":"text/plain", ".ttf":"font/ttf", ".svg":"image/svg+xml"};
const server = createServer(async (request, response) => {
  try {
    const pathname = decodeURIComponent(new URL(request.url, "http://localhost").pathname);
    const relative = pathname === "/" ? "index.html" : pathname.slice(1);
    const file = path.resolve(root, relative);
    if (!file.startsWith(root + path.sep) || !(await stat(file)).isFile()) throw Error("Not found");
    response.setHeader("Content-Type", types[path.extname(file)] || "application/octet-stream");
    if (relative === "index.html" || relative === "js/pyd4_runtime.js") {
      const source = await readFile(file, "utf8");
      const remote = relative === "index.html" ? "https://cdn.jsdelivr.net/pyodide/v314.0.7/full/"
        : "https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/";
      if (!source.includes(remote)) throw Error("Unexpected Pyodide URL");
      return response.end(source.replace(remote, "/package/"));
    }
    createReadStream(file).on("error", () => response.destroy()).pipe(response);
  } catch { response.writeHead(404).end(); }
});
server.on("error", error => { console.error(error.message); process.exitCode = 1; });
server.listen(18765, "127.0.0.1", () => {
  const url = "http://127.0.0.1:18765/?portable_ui=1";
  console.log("Dungeon Drifters U1: " + url + " (close this window to stop)");
  if (!process.argv.includes("--no-open") && process.platform === "win32")
    spawn("rundll32.exe", ["url.dll,FileProtocolHandler", url], {stdio:"ignore", detached:true}).unref();
});

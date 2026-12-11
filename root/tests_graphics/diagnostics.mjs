import {writeFile} from "node:fs/promises";
import path from "node:path";

export function diagnostics(directory) {
  const observed = [];
  return {
    watch(page, name) {
      const messages = [];
      observed.push({page, name, messages});
      page.on("pageerror", error => messages.push({type: "pageerror", text: error.message}));
      page.on("console", message => {
        if (["error", "warning"].includes(message.type())) {
          messages.push({type: message.type(), text: message.text()});
        }
      });
      page.on("requestfailed", request => messages.push({
        type: "requestfailed", url: request.url(), reason: request.failure()?.errorText,
      }));
    },
    async save(error) {
      if (!directory) return;
      const pages = await Promise.all(observed.map(async ({page, name, messages}) => {
        const state = await page.locator("#woodland-battle").getAttribute("data-stage", {timeout: 1500}).catch(() => null);
        if (error && !page.isClosed()) {
          await page.screenshot({path: path.join(directory, name + "-failure.png"), timeout: 5000}).catch(() => {});
        }
        return {name, url: page.url(), state, messages};
      }));
      await writeFile(path.join(directory, "diagnostics.json"), JSON.stringify({
        error: error ? String(error.stack ?? error) : null, pages,
      }, null, 2) + "\n");
    },
  };
}

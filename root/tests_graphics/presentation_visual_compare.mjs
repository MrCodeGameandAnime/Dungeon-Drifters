import assert from "node:assert/strict";
import {mkdir, readFile, writeFile} from "node:fs/promises";
import path from "node:path";
import {chromium} from "playwright";

const [browserDir, nativePrefix, outputDir, shiftedPath] = process.argv.slice(2);
if (!browserDir || !nativePrefix || !outputDir) {
  throw Error("Usage: node presentation_visual_compare.mjs <browser-dir> <native-prefix> <new-output-dir>");
}
await mkdir(outputDir, {recursive: false});
const browser = await chromium.launch({executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
  headless: true});
const page = await browser.newPage();
const results = [];
try {
  for (const name of ["branoc", "zhaivra", "woodland-rest"]) {
    for (const [width, height] of [[1920, 1080], [1280, 720]]) {
      const suffix = `${width}x${height}.png`;
      const browserImage = (await readFile(path.join(browserDir, `scene-${name}-${suffix}`))).toString("base64");
      const nativeImage = (await readFile(`${nativePrefix}-${name}-${suffix}`)).toString("base64");
      const shiftedImage = shiftedPath && name === "branoc" && width === 1280
        ? (await readFile(shiftedPath)).toString("base64") : null;
      const result = await page.evaluate(async ({browserImage, nativeImage, shiftedImage, width, height, name}) => {
        const canvas = () => Object.assign(document.createElement("canvas"), {width, height});
        const load = async (data) => {
          const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
          if (image.width !== width || image.height !== height) throw Error("Image dimensions differ");
          const target = canvas();
          target.getContext("2d").drawImage(image, 0, 0);
          image.close();
          return target;
        };
        const a = await load(browserImage), b = await load(nativeImage);
        const ref = a.getContext("2d").getImageData(0, 0, width, height).data;
        const test = b.getContext("2d").getImageData(0, 0, width, height).data;
        const mutant = shiftedImage ? (await load(shiftedImage)).getContext("2d").getImageData(0, 0, width, height).data : null;
        const diff = canvas(), ctx = diff.getContext("2d"), out = ctx.createImageData(width, height);
        const scale = width / 1280;
        const roi = name === "branoc" ? [580, 335, 1010, 565] : [220, 320, 1010, 565];
        let sum = 0, region = 0, shifted = 0, mutantRegion = 0, regionCount = 0, over16 = 0, over64 = 0;
        for (let y = 0; y < height; ++y) for (let x = 0; x < width; ++x) {
          const i = (y * width + x) * 4;
          const delta = [0, 1, 2].map(c => Math.abs(ref[i+c] - test[i+c]));
          const maximum = Math.max(...delta);
          sum += delta[0] + delta[1] + delta[2];
          if (maximum > 16) ++over16;
          if (maximum > 64) ++over64;
          for (let c = 0; c < 3; ++c) out.data[i+c] = Math.min(255, delta[c] * 4);
          out.data[i+3] = 255;
          if (x >= roi[0]*scale && x < roi[2]*scale && y >= roi[1]*scale && y < roi[3]*scale) {
            ++regionCount;
            region += delta[0] + delta[1] + delta[2];
            if (mutant) for (let c = 0; c < 3; ++c) mutantRegion += Math.abs(ref[i+c] - mutant[i+c]);
            const j = i - 8;
            shifted += Math.abs(ref[i] - test[j]) + Math.abs(ref[i+1] - test[j+1]) + Math.abs(ref[i+2] - test[j+2]);
          }
        }
        ctx.putImageData(out, 0, 0);
        return {mae: sum / (width*height*3), over16: over16/(width*height), over64: over64/(width*height),
          regionMae: region/(regionCount*3), shiftedRegionMae: shifted/(regionCount*3),
          shiftedAdapterRegionMae: mutant ? mutantRegion/(regionCount*3) : null, png: diff.toDataURL()};
      }, {browserImage, nativeImage, shiftedImage, width, height, name});
      if (name !== "woodland-rest") assert(result.shiftedRegionMae > result.regionMae, "2px shift must be detected");
      if (shiftedImage) assert(result.shiftedAdapterRegionMae > result.regionMae, "Adapter pivot mutation must be detected");
      const {png, ...metrics} = result;
      await writeFile(path.join(outputDir, `diff-${name}-${suffix}`), Buffer.from(png.split(",")[1], "base64"));
      results.push({name, width, height, ...metrics});
    }
  }
  await writeFile(path.join(outputDir, "metrics.json"), JSON.stringify(results, null, 2) + "\n");
  console.log(JSON.stringify(results));
} finally {
  await browser.close();
}

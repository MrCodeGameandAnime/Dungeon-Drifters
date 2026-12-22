import test from "node:test";
import assert from "node:assert/strict";
import {readFile,readdir} from "node:fs/promises";

test("resource modules have no game or browser-client module dependencies",async()=>{
  const base=new URL("../web/play/resources/",import.meta.url);
  for (const name of await readdir(base)) {
    if (!name.endsWith(".mjs")) continue;
    const source=await readFile(new URL(name,base),"utf8");
    for (const match of source.matchAll(/(?:\bfrom\s*|\bimport\s*\()\s*["']([^"']+)["']/g)) {
      const specifier=match[1];
      assert.ok(specifier.startsWith("./") && new URL(specifier,base).href.startsWith(base.href),
        name+" imports outside the resource boundary: "+specifier);
    }
  }
});

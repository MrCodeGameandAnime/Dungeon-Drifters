import {spawnSync} from "node:child_process";
import {fileURLToPath} from "node:url";
import path from "node:path";

const root=path.dirname(fileURLToPath(import.meta.url));
const args=process.argv.slice(2);
function run(command,params) {
  const result=spawnSync(command,params,{stdio:"inherit"});
  if (result.error) throw result.error;
  if (result.status!==0) process.exit(result.status??1);
}
if (args.length===0) {
  run(process.execPath,["--test",...["deadline_queue.test.mjs","delivery.test.mjs",
    "verified_images.test.mjs","batch_preparation.test.mjs","dependency_boundary.test.mjs"].map(f=>path.join(root,f))]);
} else if (args.length===2 && args[0]==="--native") {
  run("ctest",["--test-dir",args[1],"-R","^resource_(upload_policy|deadline_policy|delivery)$","--output-on-failure"]);
} else {
  throw Error("Usage: node run.mjs [--native <cmake-build-directory>]");
}

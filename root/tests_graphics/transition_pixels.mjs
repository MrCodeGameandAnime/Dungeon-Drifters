import assert from "node:assert/strict";
import {chromium} from "playwright";
import {mkdir, writeFile} from "node:fs/promises";
import path from "node:path";

const [base, output] = process.argv.slice(2);
await mkdir(output, {recursive:true});
const executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
const browser = await chromium.launch({executablePath});
try {
  const page = await browser.newPage({viewport:{width:480,height:270}});
  // Separate the two paint regions so an overlapping actor or effect cannot mask a blank.
  await page.route("**/transition-test", route => route.fulfill({contentType:"text/html", body:`
    <!doctype html><link rel="stylesheet" href="/woodland/woodland.css">
    <style>
      body { margin:0; background:lime }
      #stage { width:100vw; height:100vh }
      .woodland-layer { visibility:hidden }
      [data-layer=hero], [data-layer=foe] { visibility:visible }
      [data-layer=hero] { transform:translate(180px,200px) !important }
      [data-layer=foe] { transform:translate(1140px,200px) !important }
    </style><div id="stage"></div>`}));
  await page.goto(new URL("transition-test",base).href);
  await page.evaluate(async () => {
    const {createScene} = await import("/woodland/scene.mjs");
    const {actorLayout} = await import("/woodland/projection.mjs");
    const actors = actorLayout({combatants:[
      {instance_id:"hero",content_id:"branoc",side:"drifter"},
      {instance_id:"foe",content_id:"goblin",side:"enemy"},
    ]});
    window.mount = async () => {
      window.scene = createScene(document.querySelector("#stage"),actors,"woodland-road");
      await scene.start();
    };
    window.strike = hero => ({
      event_type:"damage", hit:true, damage:1,
      actor_instance_id:hero?"hero":"foe", target_instance_id:hero?"foe":"hero",
      action_content_id:hero?"branoc_starting_crestgrave_reaping":"enemy_goblin_move_jumping_slash",
    });
  });
  const client = await page.context().newCDPSession(page);
  const frames = [];
  client.on("Page.screencastFrame", ({data,sessionId}) => {
    frames.push(data);
    void client.send("Page.screencastFrameAck",{sessionId}).catch(()=>{});
  });
  // Weak probes must not keep disposed sheets alive.
  await page.evaluate(() => {
    window.sheets = [];
    window.liveUrls = new Set();
    const create = URL.createObjectURL.bind(URL);
    const revoke = URL.revokeObjectURL.bind(URL);
    URL.createObjectURL = blob => {
      const url = create(blob);
      liveUrls.add(url);
      return url;
    };
    URL.revokeObjectURL = url => {
      liveUrls.delete(url);
      revoke(url);
    };
    window.Image = new Proxy(Image, {
      construct(target,args) {
        const image = new target(...args);
        sheets.push(new WeakRef(image));
        return image;
      },
    });
  });
  for (const ending of ["victory","defeat"]) {
    await page.evaluate(()=>mount());
    await page.locator("[data-clip=goblin-idle]").waitFor();
    await page.waitForTimeout(250);
    await client.send("Page.startScreencast",{format:"png",everyNthFrame:1});
    await page.evaluate(async ending => {
      const play = event => scene.play(event,()=>{},new AbortController().signal,false);
      if (ending==="victory") {
        for (const hero of [true,false,true,false]) await play(strike(hero));
        const controller = new AbortController();
        const playback = scene.play(strike(true),()=>{},controller.signal,false);
        const deadline = performance.now()+10000;
        while (!document.querySelector("[data-clip=branoc-approach]")) {
          if (performance.now()>deadline) throw Error("Approach did not start");
          await new Promise(requestAnimationFrame);
        }
        controller.abort();
        await playback;
      }
      await play({event_type:ending});
    },ending);
    await client.send("Page.stopScreencast");
    await page.evaluate(()=>scene.dispose());
    assert.equal(await page.evaluate(()=>liveUrls.size),0,"Terminal sheets were not released");
  }
  for (const mode of ["abort","dispose","terminal"]) {
    await page.evaluate(()=>mount());
    await page.locator("[data-clip=goblin-idle]").waitFor();
    const outcome = await page.evaluate(async mode => {
      const controller = new AbortController();
      let feedback = 0;
      const event = mode==="terminal" ? {event_type:"victory"} : strike(true);
      const pending = scene.play(event,()=>feedback++,controller.signal,false);
      if (mode==="dispose") scene.dispose();
      else controller.abort();
      await pending;
      await new Promise(requestAnimationFrame);
      const idle = document.querySelectorAll('[data-clip$="-idle"]').length;
      scene.dispose();
      const active = sheets.filter(ref => ref.deref()?.isConnected).length;
      return {feedback,idle,active,urls:liveUrls.size};
    },mode);
    assert.deepEqual(outcome,{feedback:0,idle:mode==="dispose"?0:2,active:0,urls:0});
    // Chromium may finish cancelled image tasks after the decode promise rejects.
    // Check immediate URL release above, then allow bounded time for collection.
    let retained;
    for (let attempt=0;attempt<8;attempt++) {
      await page.evaluate(()=>new Promise(requestAnimationFrame));
      await client.send("HeapProfiler.collectGarbage");
      retained = await page.evaluate(()=>sheets.filter(ref=>ref.deref()).length);
      if (retained===0) break;
      console.log(mode,"images awaiting collection",retained);
    }
    assert.equal(retained,0,"Retained artwork after "+mode);
  }
  assert.ok(frames.length>25,"Insufficient browser frames");
  const blanks = await page.evaluate(async frames => {
    const canvas = document.createElement("canvas");
    canvas.width=480;
    canvas.height=270;
    const ctx=canvas.getContext("2d",{willReadFrequently:true});
    const blanks=[];
    for (const [index,data] of frames.entries()) {
      const image=new Image();
      image.src="data:image/png;base64,"+data;
      await image.decode();
      ctx.drawImage(image,0,0);
      for (const x of [0,240]) {
        const pixels=ctx.getImageData(x,0,240,270).data;
        let visible=0;
        for (let i=0;i<pixels.length;i+=4) {
          if (pixels[i+1]<220) visible++;
        }
        if (visible<100) blanks.push({index,x,visible});
      }
    }
    return blanks;
  },frames);
  console.log(`${frames.length} captured frames, ${blanks.length} missing actor samples`);
  for (const {index} of blanks.slice(0,5)) {
    await writeFile(path.join(output,`blank-${index}.png`),Buffer.from(frames[index],"base64"));
  }
  assert.deepEqual(blanks,[],"A combatant disappeared during playback");
} finally {
  await browser.close();
}

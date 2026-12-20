// Diagnostic-only samples. Process working sets may include shared pages;
// neither these samples nor the queue ledger measure physical GPU residency.
import {execFile} from "node:child_process";
import {promisify} from "node:util";

const run=promisify(execFile);

export async function createBudgetMemorySampler(page,browser) {
  const pageCdp=await page.context().newCDPSession(page);
  let browserCdp=null,timer=null,inFlight=null;
  const samples=[],errors=[];
  try {browserCdp=await browser.newBrowserCDPSession();}
  catch (error) {errors.push("browser CDP: "+String(error));}

  async function take(label) {
    const row={label};samples.push(row);
    try {
      row.page=await page.evaluate(()=>{
        const queues=[...(window.__r4Queues??[])].map(q=>{
          const entries=[...q.entries.values()],resident=entries.filter(e=>["active","ready"].includes(e.state))
            .reduce((n,e)=>n+e.bytes,0),temporary=entries.filter(e=>e.state==="active")
            .reduce((n,e)=>n+e.transientBytes,0);
          return {closed:q.closed,bytes:q.bytes,peak:q.peak,resident,temporary,
            other:q.bytes-resident-temporary,active:q.active,entries:entries.length};
        });
        return {at:performance.now(),queues,images:window.__r4Memory?.snapshot()??null};
      });
    } catch (error) {errors.push(label+" page: "+String(error));}
    try {row.jsHeap=await pageCdp.send("Runtime.getHeapUsage");}
    catch (error) {errors.push(label+" heap: "+String(error));}
    if (browserCdp && process.platform==="win32") {
      try {
        const {processInfo}=await browserCdp.send("SystemInfo.getProcessInfo");
        const ids=[...new Set(processInfo.map(p=>p.id).filter(id=>Number.isSafeInteger(id) && id>0))];
        if (!ids.length) throw Error("No browser process IDs");
        const command=`$p=@(Get-Process -Id ${ids.join(",")} -ErrorAction SilentlyContinue | `+
          `Select-Object Id,WorkingSet64,PrivateMemorySize64); ConvertTo-Json -InputObject $p -Compress`;
        const {stdout}=await run("powershell.exe",["-NoProfile","-NonInteractive","-Command",command],
          {windowsHide:true,timeout:5000,maxBuffer:1024*1024});
        const processes=JSON.parse(stdout),types=new Map(processInfo.map(p=>[p.id,p.type]));
        row.processes={requested:ids.length,measured:processes.length,
          rows:processes.map(p=>({id:p.Id,type:types.get(p.Id),workingSet:p.WorkingSet64,privateBytes:p.PrivateMemorySize64})),
          workingSetSum:processes.reduce((n,p)=>n+p.WorkingSet64,0),
          privateBytesSum:processes.reduce((n,p)=>n+p.PrivateMemorySize64,0)};
      } catch (error) {errors.push(label+" process: "+String(error));}
    }
    return row;
  }
  function start() {
    timer=setInterval(()=>{
      if (!inFlight) inFlight=take("periodic").finally(()=>{inFlight=null;});
    },1500);
  }
  async function stop() {clearInterval(timer);if (inFlight) await inFlight;}
  async function dispose() {await stop();await pageCdp.detach();await browserCdp?.detach();}
  return {take,start,stop,dispose,samples,errors,processMeasurement:process.platform==="win32" && !!browserCdp};
}

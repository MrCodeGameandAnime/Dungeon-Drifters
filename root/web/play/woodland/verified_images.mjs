// Verified image leases keep object URLs alive until the last consumer releases them.
export class VerifiedImages {
  constructor({fetcher = (...args)=>fetch(...args), hash = async bytes => {
    const digest=await crypto.subtle.digest("SHA-256",bytes);
    return Array.from(new Uint8Array(digest), n=>n.toString(16).padStart(2,"0")).join("");
  }, makeUrl = bytes=>URL.createObjectURL(new Blob([bytes],{type:"image/png"})),
  revoke = url=>URL.revokeObjectURL(url), decode = async url=>{
    const image=new Image(); image.decoding="async"; image.src=url; await image.decode(); return image;
  }, maxDecodes = 2, trace = ()=>{}} = {}) {
    if (!Number.isSafeInteger(maxDecodes) || maxDecodes < 1) throw Error("Invalid decode limit");
    this.io={fetcher,hash,makeUrl,revoke,decode,trace}; this.entries=new Map(); this.closed=false;
    this.maxDecodes=maxDecodes; this.active=0; this.waiters=[];
  }
  async decode(bytes, entry) {
    const signal=entry.controller.signal;
    if (this.active >= this.maxDecodes) await new Promise((resolve,reject)=>{
      const waiter={start:()=>{signal.removeEventListener("abort",abort);resolve();}};
      const abort=()=>{this.waiters=this.waiters.filter(w=>w!==waiter);reject(Error("Image lease cancelled"));};
      if (signal.aborted) return abort();
      signal.addEventListener("abort",abort,{once:true}); this.waiters.push(waiter);
    });
    else this.active++;
    try {
      if (signal.aborted) throw Error("Image lease cancelled");
      entry.url=this.io.makeUrl(bytes);
      const start=performance.now();
      try { return await this.io.decode(entry.url); }
      finally { this.io.trace({type:"decode",start,end:performance.now()}); }
    } finally {
      const next=this.waiters.shift();
      if (next) next.start(); else this.active--;
    }
  }
  acquire(digest, url, size, encodedBytes) {
    if (this.closed || !/^[a-f0-9]{64}$/.test(digest)) throw Error("Invalid image lease");
    if (encodedBytes!==undefined && (!Number.isSafeInteger(encodedBytes) || encodedBytes<1)) throw Error("Invalid image size");
    let entry=this.entries.get(digest);
    if (!entry) {
      entry={refs:0, controller:new AbortController(), url:null, size:size?.join("x"),encodedBytes};
      const current=entry, live=()=>{if (current.controller.signal.aborted) throw Error("Image lease cancelled");};
      entry.ready=(async()=>{
        const start=performance.now();
        const response=await this.io.fetcher(url,{signal:current.controller.signal,cache:"no-cache"});
        if (!response.ok) throw Error("Image unavailable");
        const bytes=await response.arrayBuffer(); live();
        if (encodedBytes!==undefined && bytes.byteLength!==encodedBytes) throw Error("Encoded image size changed");
        const fetched=performance.now(); this.io.trace({type:"fetch",start,end:fetched,bytes:bytes.byteLength});
        if (await this.io.hash(bytes)!==digest) throw Error("Image digest mismatch");
        this.io.trace({type:"hash",start:fetched,end:performance.now()});
        live(); const image=await this.decode(bytes,current); live();
        if (size && (image.naturalWidth!==size[0] || image.naturalHeight!==size[1]))
          throw Error("Image dimensions changed");
        return image;
      })().catch(error=>{this.drop(digest,current); throw error;});
      entry.ready.catch(()=>{});
      this.entries.set(digest,entry);
    }
    if (entry.size!==size?.join("x") || entry.encodedBytes!==encodedBytes) throw Error("Conflicting image dimensions");
    entry.refs++;
    let released=false;
    return {ready:entry.ready, release:()=>{
      if (released) return;
      released=true; if (--entry.refs===0) this.drop(digest,entry);
    }};
  }
  drop(digest, entry) {
    if (this.entries.get(digest)===entry) this.entries.delete(digest);
    entry.controller.abort();
    if (entry.url) {this.io.revoke(entry.url);entry.url=null;}
  }
  dispose() {
    if (this.closed) return;
    this.closed=true;
    for (const [digest,entry] of this.entries) this.drop(digest,entry);
  }
}

export function initialImages(metadata, keys, artUrl, pool, images, leases) {
  for (const key of new Set(keys.filter(Boolean))) {
    const ready=metadata.then(({assets,compiled,base})=>{
      const source=assets[key];
      if (!source || !/^[a-f0-9]{64}$/.test(source.sha256)) throw Error("Invalid image source");
      let digest=source.sha256, url=artUrl(source.path), size;
      if (compiled) {
        const clip=compiled.clips[key], artifact=clip && compiled.artifacts[clip.artifact];
        if (!artifact || clip.source_sha256!==source.sha256 ||
            !/^images\/[a-f0-9]{64}\.png$/.test(artifact.path) ||
            !artifact.path.endsWith("/"+clip.artifact+".png")) throw Error("Invalid compiled image");
        digest=clip.artifact; url=new URL("compiled-assets/"+artifact.path,base); size=artifact.size;
      }
      const lease=pool.acquire(digest,url,size); leases.push(lease); return lease.ready;
    });
    ready.catch(()=>{}); images.set(key,ready);
  }
}

export {VerifiedImages} from "../resources/verified_images.mjs";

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

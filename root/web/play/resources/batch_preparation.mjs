// A short-lived lease group. Requirements and their relative times are supplied
// by the consumer; this layer never interprets scenes or gameplay events.
export class BatchPreparation {
  constructor(queue) {this.queue=queue;this.leases=[];}
  stage(requirements,{origin=null,softLimit=this.queue.budget}={}) {
    this.clear();
    if (!Number.isFinite(softLimit) || softLimit<1 ||
        (origin!==null && (!Number.isFinite(origin) || origin<0))) return false;
    const unique=new Map();
    for (const r of requirements) {
      if (!r || typeof r.key!=="string" || !r.key || !Number.isSafeInteger(r.bytes) || r.bytes<1 ||
          !Number.isSafeInteger(r.transientBytes) || r.transientBytes<0 ||
          !Number.isFinite(r.first) || r.first<0) return false;
      const old=unique.get(r.key);
      if (old && (old.bytes!==r.bytes || old.transientBytes!==r.transientBytes)) return false;
      if (!old || r.first<old.first) unique.set(r.key,r);
    }
    const needs=[...unique.values()];
    try {
      const room=this.queue.preparationRoom(needs);
      if (!room.fits || room.required>softLimit) return false;
      for (const r of needs) {
        this.leases.push(this.queue.acquire({...r,priority:2,deadline:origin===null?Infinity:origin+r.first}));
      }
    } catch {
      this.clear();return false;
    }
    return true;
  }
  clear() {for (const lease of this.leases) lease.release();this.leases=[];}
  dispose() {this.clear();}
}

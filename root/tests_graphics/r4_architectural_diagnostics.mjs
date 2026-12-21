// Analyze the retained R4 trace without launching a browser or native host.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFile, writeFile} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {gunzipSync} from "node:zlib";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const evidence = path.resolve(root, "../docs/current/native/p6-r4-evidence");
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const raw = await readFile(path.join(evidence, "residency-budget-512-trace.json.gz"));
const trace = JSON.parse(gunzipSync(raw));
const audit = JSON.parse(await readFile(path.join(evidence, "residency-budget-512-lifetime-audit.json"), "utf8"));
assert.equal(hash(raw), audit.traceSha256);
assert.equal(trace.resources.omitted, 0);
assert.equal(trace.presentation.dropped, 0);
for (const [file, expected] of Object.entries(trace.source)) {
  assert.equal(hash(await readFile(path.join(root, file))), expected, `Source differs: ${file}`);
}

const events = trace.resources.events;
const ms = value => value == null ? null : Math.round((value - trace.input) * 10) / 10;
const round = value => Math.round(value * 10) / 10;
const required = (value, message) => { assert.ok(value, message); return value; };
const hit = required(events.find(e => e.type === "plan-resource" && e.plan === 4 && e.clips.includes("branoc-hit")), "Plan 4 hit");
const start = required(events.find(e => e.type === "playback-start" && e.plan === hit.plan), "Plan start");
const decision = required(events.find(e => e.type === "selection-decision" && e.scene === hit.scene && e.key === hit.key && e.at <= hit.deadline), "Hit selection");
const request = required(events.find(e => e.type === "queue-request" && e.scene === hit.scene && e.key === hit.key && Math.abs(e.at - decision.at) < 5), "Hit request");
const hold = required(events.find(e => e.type === "hold-start" && e.context?.phase === "playback" && e.context.plan === hit.plan && e.missing.includes(hit.key)), "Hit hold");
const holdEnd = required(events.find(e => e.type === "hold-end" && e.holdId === hold.id), "Hit hold end");
const starts = events.filter(e => e.type === "playback-start");
const wasm = trace.presentation.events.filter(e => e.type === "wasm-plan");
assert.equal(starts.length, wasm.length);
const known = wasm[starts.indexOf(start)].end;
const uses = events.filter(e => e.type === "plan-resource" && e.scene === hit.scene && e.plan === hit.plan && e.firstMs > 0)
  .map(e => ({clips: e.clips, key: e.key, firstMs: e.firstMs, deadlineMs: ms(e.deadline)}));
const hitLife = required(audit.lifetimes.find(r => r.scene === request.scene && r.request === request.request), "Hit lifetime");
const openings = audit.holds.filter(h => h.afterInput && h.phase === "opening").map(h => {
  assert.equal(h.missing.length, 1);
  const {clips, key, request: r, priorEvictionMs} = h.missing[0];
  return {plan: h.plan, clips, key, planKnownMs: h.planKnownMs, holdMs: h.durationMs,
    priorEvictionMs, requestMs: r.createdMs, readyMs: r.readyMs, baseBytes: r.baseBytes,
    temporaryBytes: r.temporaryBytes, fetchMs: r.fetchMs, verifyMs: r.verifyMs,
    decodeMs: r.decodeMs, waits: r.waits};
});
assert.equal(openings.length, 4);
const firstKnown = openings[0].planKnownMs;
for (const opening of openings) {
  opening.residentAtFirstPlan = audit.lifetimes.some(r => r.scene === hit.scene && r.key === opening.key &&
    r.readyMs != null && r.readyMs <= firstKnown && (r.droppedMs == null || r.droppedMs > firstKnown));
}

// Frozen-trace sensitivity, not a live scheduler simulation. Keep each prior
// resource until its recorded reload, remove that reload, and leave every other
// recorded allocation/eviction unchanged. A result over budget is not feasible
// without changing other decisions; a result below it does not prove feasibility.
const names = ["goblin_lord-approach", "goblin-approach", "goblin_warrior-approach"];
const changes = names.map(name => {
  const row = required(audit.reloads.find(r => r.clips.includes(name)), `Reload ${name}`);
  const match = (type, id) => required(events.find(e => e.type === type && e.scene === row.scene && e.request === id &&
    (type !== "queue-reservation-release" || e.reason === "drop")), `${type} ${name}`);
  return {name, old: match("queue-reservation-release", row.prior.request),
    load: match("queue-reservation", row.reload.request), done: match("queue-temporary-release", row.reload.request),
    base: row.prior.baseBytes, reloadBase: row.reload.baseBytes, temp: row.reload.temporaryBytes};
});
const totalTypes = new Set(["queue-reservation", "queue-temporary-release", "queue-reservation-release",
  "queue-load-failed", "frame-reservation", "frame-reservation-release", "queue-load-settled"]);
const frozenRetention = [];
for (let mask = 1; mask < 1 << changes.length; mask++) {
  const chosen = changes.filter((_, i) => mask & (1 << i));
  const deltas = new Map();
  const add = (id, value) => deltas.set(id, (deltas.get(id) ?? 0) + value);
  for (const c of chosen) {
    assert.equal(c.base, c.reloadBase);
    add(c.old.id, c.base); add(c.load.id, -c.reloadBase - c.temp); add(c.done.id, c.temp);
  }
  let delta = 0, peak = -1, peakAt = null;
  for (const e of events) {
    delta += deltas.get(e.id) ?? 0;
    if (e.scene === hit.scene && totalTypes.has(e.type) && typeof e.total === "number" && e.total + delta > peak) {
      peak = e.total + delta; peakAt = ms(e.at);
    }
  }
  assert.equal(delta, 0);
  frozenRetention.push({retained: chosen.map(c => c.name), peakBytes: peak, peakMiB: Math.round(peak / 1048576 * 100) / 100, peakMs: peakAt});
}
const result = {
  schema: 1, traceSha256: hash(raw), baseline: trace.baseline, sourceVerification: trace.source,
  configuration: {hardBytes: 512 * 1048576, softBytes: 256 * 1048576 * 0.72, lookaheadMs: 750},
  hitSelection: {plan: hit.plan, planKnownMs: ms(known), playbackOriginMs: ms(start.origin),
    deadlineMs: ms(hit.deadline), firstImminentWindowMs: ms(start.origin + hit.firstMs - 750),
    selectedMs: ms(decision.at), requestedMs: ms(request.at), readyMs: hitLife.readyMs,
    holdStartMs: ms(hold.start), holdEndMs: ms(holdEnd.end), holdMs: round(holdEnd.end - hold.start),
    selectedBytes: decision.selectedBytes, candidateBytes: decision.candidateBytes, room: decision.room,
    fetchMs: hitLife.fetchMs, verifyMs: hitLife.verifyMs, decodeMs: hitLife.decodeMs, uses},
  openings, frozenRetention,
  limitations: ["Selection trace records exceptions, not every suppressed candidate or full iteration.",
    "Batch availability is inferred from the single accepted input and browser dispatch source; no batch arrival timestamp was captured.",
    "Frozen retention changes only the named charges and reloads; it does not model rescheduling, altered evictions or physical memory."]
};
const json = JSON.stringify(result, null, 2) + "\n";
if (process.argv[2]) await writeFile(process.argv[2], json);
else process.stdout.write(json);

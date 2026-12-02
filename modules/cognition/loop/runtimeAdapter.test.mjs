import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs";
import { ingestRecall } from "./runtimeAdapter.mjs"; import { verify, select } from "./store.mjs"; import { latestAttribution } from "./loop.mjs";
const live = JSON.parse(fs.readFileSync(new URL("./fixtures/recall-live-2026-12-02.json", import.meta.url)));
const P = { by: "claude", at: "2026-12-02T23:00:00Z" };
test("WP4: live recall ingested; success, failure and governance hold classified; supersession re-attributes", () => {
  const { log, added } = ingestRecall([], live, P); assert.equal(added, 3); assert.ok(verify(log).ok);
  const ep = Object.fromEntries(select(log, "episode").map((e) => [e.body.runtimeSeq, e.body.subject]));
  assert.equal(latestAttribution(log, ep[132]).body.outcome, "success");          // older record without classification
  const a133 = select(log, "attribution", (b) => b.subject === ep[133]);
  assert.equal(a133.length, 2); assert.equal(a133[0].body.outcome, "failure"); assert.equal(a133[1].body.outcome, "unknown");  // history kept
  assert.equal(latestAttribution(log, ep[135]).body.causes[0].code, "governance_hold");
  assert.equal(ingestRecall(log, live, P).added, 0);                               // idempotent
  assert.ok(!JSON.stringify(select(log, "episode")).includes("candidateId"));     // structural fields only
});

import test from "node:test"; import assert from "node:assert/strict";
import { collect, render, loadLangs } from "./build.mjs";
test("i18n: every language has every key", () => { const L = loadLangs(); assert.ok(L.de && L.en); for (const k of Object.keys(L.de)) assert.ok(k in L.en, k); for (const k of Object.keys(L.en)) assert.ok(k in L.de, k); });
test("real data only; missing data renders as unknown, never as a number", () => {
  const d = collect({ runTests: false }); assert.ok(d.store.chain.ok); assert.equal(d.store.episodes, 3);
  const html = render({ ...d, registry: null, tokens: null, tests: null }, loadLangs());
  assert.ok((html.match(/data-t="unknown"/g) ?? []).length >= 3);
  assert.ok(!/password|api[_-]?key|BEGIN [A-Z ]*PRIVATE|\.env\b/i.test(html));
});

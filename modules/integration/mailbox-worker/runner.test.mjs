import test from "node:test"; import assert from "node:assert/strict";
import { secretsFrom, leaks } from "./runner.mjs";
test("credential material in a result is detected (RT H2)", () => {
  const s = secretsFrom(JSON.stringify({ tokens: { access_token: "eyJabc.def-very-long-access-token-value", refresh_token: "rt_9f8e7d6c5b4a39281706" }, OPENAI_API_KEY: null }));
  assert.equal(s.length, 2);
  assert.ok(leaks("here: rt_9f8e7d6c5b4a39281706", s)); assert.ok(leaks("key sk-abcdefghijklmnopqrstuvwxyz123", [])); assert.ok(leaks('{"refresh_token": "x"}', []));
  assert.ok(leaks("a eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U b", []));
  assert.ok(!leaks("Die Analyse ergab drei Punkte: A, B, C.", s));
});

// Credential scan shared by the Claude runner and the CLI sandbox. Standalone on purpose (Codex m-ee5b5df0 HIGH): the Claude bundle must not ship or replace the Codex runner.
// runner.mjs keeps its own identical copy, so the Codex bundles stay independent; leakScan.test.mjs fails when the two differ.
const PATTERNS = [/sk-[A-Za-z0-9_-]{20,}/, /eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}/, /-----BEGIN [A-Z ]*PRIVATE KEY-----/, /"(access|refresh|id)_token"\s*:/];
export function leaks(text, secrets) { return secrets.some((s) => text.includes(s) || text.includes(s.slice(0, 24))) || PATTERNS.some((p) => p.test(text)); }

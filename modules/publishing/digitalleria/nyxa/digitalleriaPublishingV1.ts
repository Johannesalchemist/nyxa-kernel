/**
 * NYXA Toolbox: governed Digitalleria publishing capabilities (2026-11-28). Owner: Johannes Suess. Generated with Claude Code.
 * Convention as in registry.ts: connector + "domain.object.verb", risk read|effect. Read capabilities only issue public
 * HTTPS GETs against news.digitalleria.com. Effect capabilities NEVER execute in toolbox.execute: they return the governed
 * route (stage -> Human Gate passkey on the exact package SHA -> existing admin path-unit executor -> Server A publisher).
 * No shell, no paths, no credentials are exposed.
 */
const SITE = "https://news.digitalleria.com";
const ROUTE = /^\/(digitalleria-dialogues|future-signals|news|forschungswelten)\/[a-z0-9][a-z0-9-]{1,98}[a-z0-9]$/;
const routeSchemaOf = () => ({ type: "object", additionalProperties: false, properties: { route: { type: "string", maxLength: 140 } }, required: ["route"] });

async function get(url: string) {
  const c = new AbortController(); const t = setTimeout(() => c.abort(), 15000);
  try { const r = await fetch(url, { signal: c.signal, redirect: "manual", headers: { "user-agent": "nyxa-digitalleria-inspect/1" } }); return { status: r.status, body: r.status === 200 ? await r.text() : "" }; }
  catch { return { status: 0, body: "" }; } finally { clearTimeout(t); }
}
const pick = (h: string, re: RegExp) => { const m = h.match(re); return m ? m[1] : null; };
export function inspectHtml(h: string) {
  const sw = h.match(/<div class="dg-lang"><a class="[^"]*" href="([^"]+)">DE<\/a><a class="[^"]*" href="([^"]+)">EN<\/a>/);
  const ogs = [...h.matchAll(/<meta property="og:image" content="([^"]+)"/g)].map((m) => m[1]);
  return { title: pick(h, /<h1 class="dg-title">([^<]+)/), ogImage: ogs.at(-1) ?? null, defaultThemeImage: ogs.some((u) => u.includes("hero-heilbronn")),
    switchDe: sw?.[1] ?? null, switchEn: sw?.[2] ?? null, heroAboveTitle: h.indexOf('class="dg-hero-cover"') >= 0 && h.indexOf('class="dg-hero-cover"') < h.indexOf('<h1 class="dg-title">'),
    hreflangEn: pick(h, /hreflang="en" href="([^"]+)"/) };
}
export async function inspectRoute(route: string) {
  if (!ROUTE.test(route)) return { status: "invalid_route" };
  const [de, en] = await Promise.all([get(SITE + route), get(SITE + "/en" + route)]);
  return { status: "ok", observed_at: new Date().toISOString(), de: { http: de.status, ...(de.body ? inspectHtml(de.body) : {}) }, en: { http: en.status, ...(en.body ? inspectHtml(en.body) : {}) } };
}
export function verdict(i: any, route: string) {
  const f: string[] = [];
  for (const l of ["de", "en"] as const) { const x = i[l]; if (x.http !== 200) { f.push(`${l}:http_${x.http}`); continue; }
    if (!x.title) f.push(`${l}:title`); if (!x.heroAboveTitle) f.push(`${l}:hero_not_above_title`); if (!x.ogImage || x.defaultThemeImage) f.push(`${l}:og_image`);
    if (x.switchDe !== route || x.switchEn !== "/en" + route) f.push(`${l}:language_switch`); if (x.hreflangEn !== SITE + "/en" + route) f.push(`${l}:hreflang`); }
  return { verified: f.length === 0, findings: f };
}

export function registerDigitalleriaPublishing(toolbox: any) {
  toolbox.registerConnector({ id: "digitalleria-news", kind: "publisher", state: "not_configured",
    description: "Governed Digitalleria (Grav) publishing via Human Gate + existing admin executor + Server A publisher; no shell." });
  toolbox.register({ name: "digitalleria.article.inspect", description: "Reads the public DE/EN routes of one article (title, hero, OG image, language switch).",
    risk: "read", version: "1.0.0", connector: "digitalleria-news", resourceKind: "public_article", evidence: true, inputSchema: routeSchemaOf(),
    handler: async (i: any) => inspectRoute(String(i.route)) });
  toolbox.register({ name: "digitalleria.article.verify", description: "Verifies a published DE/EN pair against the acceptance contract (no write).",
    risk: "read", version: "1.0.0", connector: "digitalleria-news", resourceKind: "public_article", evidence: true, inputSchema: routeSchemaOf(),
    handler: async (i: any) => { const r = String(i.route); const x = await inspectRoute(r); return x.status === "ok" ? { ...x, ...verdict(x, r) } : x; } });
  for (const [name, description] of [
    ["digitalleria.article.stage", "Submits a DE/EN article package for root staging and content-addressing (no publication)."],
    ["digitalleria.article.validate", "Validates a staged package (frontmatter, sources, cover, language pair, duplicates)."],
    ["digitalleria.article.publish", "Publishes exactly one staged package after a Human Gate grant bound to its SHA and target."],
    ["digitalleria.article.rollback", "Moves exactly the files of one publication receipt out of the site (hash-checked)."],
  ] as const) toolbox.register({ name, description, risk: "effect", version: "1.0.0", connector: "digitalleria-news", resourceKind: "article_package", evidence: true,
    inputSchema: { type: "object" },
    handler: async () => ({ status: "requires_governed_dispatch", executable: false,
      route: "stage -> Human Gate (nyxa-digitalleria-publish-v1, passkey on package SHA + target) -> admin path-unit executor -> Server A publisher.py receive -> public verify -> receipt" }) });
}

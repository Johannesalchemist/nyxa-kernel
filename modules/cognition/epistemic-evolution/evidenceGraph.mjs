/**
 * EA-02 Evidenz-Provenienz und Unabhängigkeit (DRAFT, Sandbox). Reine Funktionen.
 * Grundsatz: Wiederholung ist kein Erkenntnisgewinn. Unabhängigkeit = disjunkte Wurzelursprünge im Provenienzgraphen. Unbekannte Herkunft gilt NIE als unabhängig.
 */
export const UNKNOWN_ORIGIN = "?unknown";
/** Wurzelursprünge eines Evidenzeintrags: eigene `origins` plus die aller `derivedFrom`-Einträge (zyklensicher). Leer/null → unbekannt. */
export function rootOrigins(item, byId, seen = new Set()) {
  if (seen.has(item.id)) return new Set(); seen.add(item.id); const out = new Set(item.origins ?? []);
  for (const d of item.derivedFrom ?? []) { const p = byId.get(d); if (!p) { out.add(UNKNOWN_ORIGIN); continue; } for (const o of rootOrigins(p, byId, seen)) out.add(o); }
  if (out.size === 0) out.add(UNKNOWN_ORIGIN); return out;
}
/** Komponenten gemeinsamer Ursprünge. Alle Einträge mit unbekanntem Ursprung bilden eine Komponente, die NICHT zur Unabhängigkeit zählt. */
export function components(items, byId) {
  const parent = new Map(items.map((e) => [e.id, e.id])); const find = (x) => { while (parent.get(x) !== x) { parent.set(x, parent.get(parent.get(x))); x = parent.get(x); } return x; };
  const first = new Map(); const roots = new Map(items.map((e) => [e.id, rootOrigins(e, byId)]));
  for (const e of items) for (const o of roots.get(e.id)) { if (first.has(o)) parent.set(find(e.id), find(first.get(o))); else first.set(o, e.id); }
  const comp = new Map(); for (const e of items) { const r = find(e.id); (comp.get(r) ?? comp.set(r, []).get(r)).push(e); }
  return [...comp.values()].map((c) => ({ items: c, unknown: c.some((e) => roots.get(e.id).has(UNKNOWN_ORIGIN)) }));
}
/** Anzahl unabhängiger Evidenzen (bekannte Komponenten); mehrfach zitierte gemeinsame Quelle zählt einmal. */
export const independentCount = (items, byId) => components(items, byId).filter((c) => !c.unknown).length;

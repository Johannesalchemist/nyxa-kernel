# ADR-0006 Statussemantik: Review, Test, Verifikation, Produktivvalidierung

Status: accepted (Ari-Direktive 2026-12-09)

## Entscheidung
Fuer jede sicherheitsrelevante Aenderung gelten getrennte, nicht ineinander ueberfuehrbare Zustaende:

| Zustand | Bedeutung | Nachweis | wer setzt |
|---|---|---|---|
| `REVIEW_COMPLETED` | Review durchgefuehrt, Befunde liegen vor | Review-Nachricht COMPLETED/VERIFIED | Reviewer |
| `IMPLEMENTED_TESTED` | Befunde umgesetzt, positive+negative Tests gruen | Commit + Testvektor | Implementierer |
| `INDEPENDENTLY_VERIFIED` | Re-Review durch eine andere Instanz ohne offene HIGH | Re-Review-Nachricht, Snapshot-Commit | unabhaengiger Reviewer |
| `PRODUCTION_VALIDATED` | eingespielt, Wirkung im Betrieb nachgewiesen | Admin-Receipt APPLIED + `--verify` + Observability | Human Gate + Betrieb |

Regeln:
- Ein Mailbox-Zustand `VERIFIED` auf einer Review-Nachricht bedeutet nur `REVIEW_COMPLETED`.
- Solange ein HIGH-Befund offen oder teilweise behoben ist, ist der Codestand hoechstens `IMPLEMENTED_TESTED`.
- Ein Zustand wird nur mit dem genannten Nachweis gesetzt; ein spaeterer Zustand impliziert keinen frueheren, der fehlt.
- Live/Produktivfreigabe setzt `INDEPENDENTLY_VERIFIED` voraus, `PRODUCTION_VALIDATED` erst nach Wirkungsnachweis.

## Anlass
Review m-643c015a wurde als VERIFIED markiert, obwohl H6 und H8 offen waren.

## Verknuepfung
Lessons-Register: `docs/lessons/mailbox-worker-review-lessons.json` (Tests: `docs/lessons/lessons.test.mjs`).

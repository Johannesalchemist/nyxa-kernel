#!/bin/bash
# Order chain follow-up: restart the two remaining long-lived consumers of the runtime dist (unbound Claude bridge and the
# tunnel client's runtime child) so that they load the order-chain wiring. No file changes. Admin bundle.
set -u; SVC="nyxa-claude-mcp-bridge.service nyxa-tunnel-client.service"; D=/opt/nyxa-governed-memory-mcp-runtime/dist
case "${1:-}" in
--apply) grep -q 'case "nyxa.order.passport"' $D/server.js || { echo ORDER_CHAIN_NOT_INSTALLED; exit 3; }
  systemctl restart $SVC; sleep 5; for u in $SVC; do systemctl is-active --quiet $u || { echo "DOWN $u"; exit 4; }; done; echo CONSUMERS_RESTARTED;;
--verify) for u in $SVC; do systemctl is-active --quiet $u || exit 1; t=$(systemctl show -p ActiveEnterTimestampMonotonic --value $u); [ "$t" -gt 0 ] || exit 1; done; echo CONSUMERS_VERIFIED;;
--rollback) echo NOTHING_TO_ROLL_BACK;;
*) exit 2;;
esac

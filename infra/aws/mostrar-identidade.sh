#!/usr/bin/env bash
# Mostra como o fluxo atual do GitHub se identifica à AWS. Só exibe os campos da lista; o token nunca é impresso nem gravado.
set -euo pipefail
curl -fsS -H "Authorization: bearer $ACTIONS_ID_TOKEN_REQUEST_TOKEN" "$ACTIONS_ID_TOKEN_REQUEST_URL&audience=sts.amazonaws.com" | python3 -c '
import base64, json, sys
corpo = json.load(sys.stdin)["value"].split(".")[1]
c = json.loads(base64.urlsafe_b64decode(corpo + "=" * (-len(corpo) % 4)))
for k in ("aud", "sub", "repository_id", "repository_owner_id", "ref", "environment", "workflow", "workflow_ref", "job_workflow_ref"):
    print("IDENTIDADE", k, "=", c.get(k))'

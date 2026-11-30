#!/usr/bin/env bash
# Fase 3: grupo com tags + storage, factories dev (sem Git) e prd, identidade do CD, RBAC e budget, via Bicep.
# Uso: bash scripts/02_infra.sh [validate|whatif|deploy]   (padrão: os três, nessa ordem)
source "$(dirname "$0")/_common.sh"
guard_subscription
MODO="${1:-all}"
BICEP="$REPO_ROOT/infra/bicep/main.bicep"
PARAMS="$REPO_ROOT/infra/bicep/main.parameters.local.json"

# Parâmetros reais só no arquivo local (ignorado): e-mail e object ID lidos em tempo de execução.
EMAIL=$(az account show --query user.name -o tsv)
OID=$(az ad signed-in-user show --query id -o tsv)
INICIO_MES="$(date +%Y-%m)-01"
TAGS_JSON=$(printf '{"projeto":"dio-azure-databricks","ambiente":"dev","dono":"%s","centro-de-custo":"%s","desafio":"%s","criado-via":"bicep","expira-em":"%s"}' \
  "$TAG_DONO" "$TAG_CENTRO_CUSTO" "$TAG_DESAFIO" "$TAG_EXPIRA_EM")
cat > "$PARAMS" <<EOF
{
  "\$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
  "contentVersion": "1.0.0.0",
  "parameters": {
    "tags": { "value": $TAGS_JSON },
    "uploaderObjectId": { "value": "$OID" },
    "gitDuranteCriacao": { "value": false },
    "budgetAmount": { "value": $BUDGET_RG_VALOR },
    "budgetStartDate": { "value": "$INICIO_MES" },
    "alertEmail": { "value": "$EMAIL" }
  }
}
EOF

log "Grupo $RG em $LOCATION com tags"
# shellcheck disable=SC2046
az group create -n "$RG" -l "$LOCATION" --tags $(tags_args) -o none

if [[ "$MODO" == all || "$MODO" == validate ]]; then
  log "validate"
  az deployment group validate -g "$RG" -f "$(win "$BICEP")" -p @"$(win "$PARAMS")" --query "properties.provisioningState" -o tsv \
    | tee "$EVID/03-validate.txt"
fi
if [[ "$MODO" == all || "$MODO" == whatif ]]; then
  log "what-if"
  az deployment group what-if -g "$RG" -f "$(win "$BICEP")" -p @"$(win "$PARAMS")" --no-pretty-print -o json \
    | "$PY" -c "import sys,json; d=json.load(sys.stdin); [print(c['changeType'], c['resourceId'].split('/providers/')[-1]) for c in d['changes']]" \
    | sanitize | tee "$EVID/03-what-if.txt"
fi
if [[ "$MODO" == all || "$MODO" == deploy ]]; then
  log "deploy"
  az deployment group create -g "$RG" -n "desafio04-infra" -f "$(win "$BICEP")" -p @"$(win "$PARAMS")" \
    --query "{estado:properties.provisioningState, saidas:properties.outputs}" -o json | sanitize | tee "$EVID/03-deploy.json"
  az resource list -g "$RG" --query "[].{tipo:type, nome:name, ambiente:tags.ambiente, desafio:tags.desafio}" -o table \
    | tee "$EVID/03-recursos.txt"
  for f in "$ADF_DEV" "$ADF_PRD"; do
    az resource show -g "$RG" -n "$f" --resource-type Microsoft.DataFactory/factories \
      --query "{factory:name, git:properties.repoConfiguration}" -o json
  done | sanitize | tee "$EVID/03-factories-git.json"
fi

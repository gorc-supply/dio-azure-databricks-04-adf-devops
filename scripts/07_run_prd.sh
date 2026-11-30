#!/usr/bin/env bash
# Fase 7: UMA execução do pl_master no factory prd (implantado só pela esteira), para provar que o que o CD levou
# funciona. Gera 3 execuções de pipeline (master + 2 filhas), que contam no teto de 8 do laboratório.
source "$(dirname "$0")/_common.sh"
guard_subscription
BASE="https://management.azure.com$(factory_id "$ADF_PRD")"
log "pl_master no $ADF_PRD"
RUN=$(az rest --method post --url "$BASE/pipelines/pl_master/createRun?api-version=$ADF_API" --query runId -o tsv)
while :; do
  ST_RUN=$(az rest --method get --url "$BASE/pipelineruns/$RUN?api-version=$ADF_API" --query status -o tsv)
  [[ "$ST_RUN" =~ ^(InProgress|Queued)$ ]] || break
  sleep 15
done
DE=$(date -u -d '-2 hour' +%Y-%m-%dT%H:%M:%SZ); ATE=$(date -u -d '+1 hour' +%Y-%m-%dT%H:%M:%SZ)
{
  echo "# Execuções no $ADF_PRD"
  az rest --method post --url "$BASE/queryPipelineRuns?api-version=$ADF_API" \
    --body "{\"lastUpdatedAfter\":\"$DE\",\"lastUpdatedBefore\":\"$ATE\"}" \
    --query "value[].{pipeline:pipelineName, status:status, duracaoMs:durationInMs}" -o table
  echo; echo "# Bronze depois da execução (cabeçalho de fornecedores)"
  az storage fs file list --account-name "$ST" --auth-mode login -f bronze --path erp_almoxarifado --recursive \
    --query "[?!isDirectory].{arquivo:name, bytes:contentLength, alterado:lastModified}" -o table
} | tee "$EVID/07-execucao-prd.txt"
TMPF=$(mktemp)
az storage fs file download --account-name "$ST" --auth-mode login -f bronze \
  -p erp_almoxarifado/fornecedores/fornecedores.txt -d "$(win "$TMPF")" --overwrite -o none
head -2 "$TMPF" | sanitize | tee -a "$EVID/07-execucao-prd.txt"
rm -f "$TMPF"
[[ "$ST_RUN" == Succeeded ]] || { echo "pl_master no prd terminou com $ST_RUN" >&2; exit 1; }

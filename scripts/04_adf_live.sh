#!/usr/bin/env bash
# Fase 4: implanta os artefatos de infra/adf-live/ direto no modo publicado (live) do factory dev, como se fosse um
# factory legado sem Git. Usa a API REST do ARM (az rest), na ordem das dependências.
# Uso: bash scripts/04_adf_live.sh [run [pipeline]]   (run = dispara UMA execução, padrão pl_master, e espera)
source "$(dirname "$0")/_common.sh"
guard_subscription
BASE="https://management.azure.com$(factory_id "$ADF_DEV")"
SRC="$REPO_ROOT/infra/adf-live"

put() {  # put <tipo-rest> <arquivo>
  local nome corpo
  nome=$(basename "$2" .json)
  corpo=$(sed "s/__STORAGE__/$ST/g" "$2")
  az rest --method put --url "$BASE/$1/$nome?api-version=$ADF_API" --body "$corpo" \
    --query "{nome:name, tipo:type}" -o tsv
}

{
  for f in "$SRC"/linkedService/*.json; do put linkedservices "$f"; done
  for f in "$SRC"/dataset/*.json; do put datasets "$f"; done
  for f in pl_demo_wait pl_raw_para_bronze pl_master; do put pipelines "$SRC/pipeline/$f.json"; done
  for f in "$SRC"/trigger/*.json; do put triggers "$f"; done
  az rest --method get --url "$BASE/triggers?api-version=$ADF_API" \
    --query "value[].{gatilho:name, estado:properties.runtimeState}" -o tsv
} | tee "$EVID/04-adf-live.txt"

if [[ "${1:-}" == run ]]; then
  PL="${2:-pl_master}"
  log "Execução de $PL no dev (conta no teto de 8)"
  RUN=$(az rest --method post --url "$BASE/pipelines/$PL/createRun?api-version=$ADF_API" --query runId -o tsv)
  while :; do
    ST_RUN=$(az rest --method get --url "$BASE/pipelineruns/$RUN?api-version=$ADF_API" --query status -o tsv)
    [[ "$ST_RUN" =~ ^(InProgress|Queued)$ ]] || break
    sleep 15
  done
  DE=$(date -u -d '-1 hour' +%Y-%m-%dT%H:%M:%SZ); ATE=$(date -u -d '+1 hour' +%Y-%m-%dT%H:%M:%SZ)
  az rest --method post --url "$BASE/queryPipelineRuns?api-version=$ADF_API" \
    --body "{\"lastUpdatedAfter\":\"$DE\",\"lastUpdatedBefore\":\"$ATE\"}" \
    --query "value[].{pipeline:pipelineName, status:status, duracaoMs:durationInMs}" -o table \
    | tee -a "$EVID/04-execucao-dev.txt"
  [[ "$ST_RUN" == Succeeded ]] || { echo "$PL terminou com $ST_RUN" >&2; exit 1; }
fi

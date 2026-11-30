#!/usr/bin/env bash
# Limpeza do Desafio 4 (mesmo dia). Rode só depois dos prints verificados e da publicação segura.
#   1. Apaga o grupo rg-dio-dbx-dev-brs-004: os dois factories, o storage, a managed identity da service connection
#      (com a credencial federada) e as atribuições de papel feitas nele. O budget do grupo é apagado à parte.
#   2. Apaga a service connection e deixa o pipeline só manual (queueStatus disabled) e sem validação de PR,
#      porque os factories deixam de existir.
#   3. O agente self-hosted é removido por scripts/agente/instalar-agente.ps1 -Remover (PowerShell).
# Organização, projeto e repositório no Azure DevOps ficam (gratuitos, histórico do portfólio).
source "$(dirname "$0")/_common.sh"
guard_subscription
cd "$REPO_ROOT"
OUT="$EVID/99-limpeza.txt"
{
  echo "# Limpeza $(date '+%d/%m/%Y %H:%M')"
  log "Azure DevOps: service connection, pipeline e política"
  "$PY" "$(win "$REPO_ROOT/tools/azdo.py")" sc-apagar
  "$PY" "$(win "$REPO_ROOT/tools/azdo.py")" desligar
  "$PY" "$(win "$REPO_ROOT/tools/azdo.py")" policy-desligar
  log "Budget do grupo"
  az consumption budget delete --budget-name "$BUDGET" -g "$RG" 2>/dev/null && echo "budget $BUDGET apagado" || echo "budget $BUDGET já não existia"
  log "Grupo $RG (leva alguns minutos)"
  if [[ $(az group exists -n "$RG") == true ]]; then
    az group delete -n "$RG" --yes
  fi
  echo "grupo $RG existe? $(az group exists -n "$RG")"
  echo "budgets restantes na assinatura:"
  az consumption budget list --query "[].{nome:name, valor:amount}" -o tsv 2>/dev/null
  echo "grupos com tag desafio=04:"
  az group list --tag desafio=04 --query "[].name" -o tsv
  "$PY" "$(win "$REPO_ROOT/tools/azdo.py")" status
} 2>&1 | sanitize | tee "$OUT"

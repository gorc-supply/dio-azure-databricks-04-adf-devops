#!/usr/bin/env bash
# Fase 3: gera os .txt do ERP fictício (data/generate.py, semente 2026) e sobe para o contêiner raw.
# Autenticação: Entra ID do usuário (--auth-mode login); a chave da conta está desligada no storage.
source "$(dirname "$0")/_common.sh"
guard_subscription
"$PY" "$(win "$REPO_ROOT/data/generate.py")"
log "Upload para $ST/raw (pode levar alguns segundos até o RBAC propagar)"
for i in 1 2 3 4 5 6; do
  if az storage blob upload-batch --account-name "$ST" --auth-mode login -d raw -s "$(win "$REPO_ROOT/data/out/raw")" \
       --overwrite -o none 2>/dev/null; then break; fi
  log "RBAC ainda propagando, tentativa $i"; sleep 20
done
az storage fs file list --account-name "$ST" --auth-mode login -f raw --path erp_almoxarifado --recursive \
  --query "[?!isDirectory].{arquivo:name, bytes:contentLength}" -o table | tee "$EVID/03-raw.txt"

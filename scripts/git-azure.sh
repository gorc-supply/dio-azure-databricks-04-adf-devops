#!/usr/bin/env bash
# git push/fetch no Azure Repos com token Microsoft Entra de curta duração (sem PAT, sem Git Credential Manager).
# Funciona porque a organização está ligada ao mesmo diretório da assinatura (ADR-003).
# O token vai por variável de ambiente do git (GIT_CONFIG_*), não aparece na linha de comando nem em arquivo.
#
# Uso: bash scripts/git-azure.sh push azure main
#      bash scripts/git-azure.sh fetch azure
set -euo pipefail
cd "$(dirname "$0")/.."
bash scripts/check-secrets.sh >/dev/null || { echo "check-secrets reprovou; nada foi enviado" >&2; exit 1; }
T=$(az account get-access-token --resource 499b84ac-1321-427f-aa17-267ca6975798 --query accessToken -o tsv)
GIT_CONFIG_COUNT=2 \
GIT_CONFIG_KEY_0=http.https://dev.azure.com/.extraHeader GIT_CONFIG_VALUE_0="Authorization: Bearer $T" \
GIT_CONFIG_KEY_1=credential.helper GIT_CONFIG_VALUE_1= \
GIT_TERMINAL_PROMPT=0 git "$@"

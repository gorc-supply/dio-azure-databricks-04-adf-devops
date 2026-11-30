#!/usr/bin/env bash
# Variáveis e travas comuns aos scripts do Desafio 4 (Git Bash no Windows ou Azure Cloud Shell).
set -euo pipefail
export MSYS_NO_PATHCONV=1   # o Git Bash converteria "/subscriptions/..." num caminho do Windows
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
[[ -f "$REPO_ROOT/.env" ]] && set -a && source "$REPO_ROOT/.env" && set +a

EXPECTED_SUBSCRIPTION="${EXPECTED_SUBSCRIPTION:-Azure subscription 1}"
LOCATION="${LOCATION:-brazilsouth}"
TAG_DONO="${TAG_DONO:-gorc-supply}"; TAG_CENTRO_CUSTO="${TAG_CENTRO_CUSTO:-cc-estudos-dados}"
TAG_DESAFIO="${TAG_DESAFIO:-04}"; TAG_EXPIRA_EM="${TAG_EXPIRA_EM:-$(date +%Y-%m-%d)}"
BUDGET_RG_VALOR="${BUDGET_RG_VALOR:-15}"

RG="rg-dio-dbx-dev-brs-004"
ST="stdiodbxdevbrs004"
ADF_DEV="adf-dio-dbx-dev-brs-004"
ADF_PRD="adf-dio-dbx-prd-brs-004"
ID_CICD="id-dio-dbx-cicd-brs-004"
BUDGET="budget-dio-dbx-dev-brs-004"
ADF_API="2018-06-01"
EVID="$REPO_ROOT/evidencias"; mkdir -p "$EVID" "$EVID/raw"

# Caminho de arquivo para programas Windows (az.cmd) quando a conversão automática está desligada.
win() { if command -v cygpath >/dev/null; then cygpath -w "$1"; else echo "$1"; fi; }

log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }

# Trava: só roda na assinatura de avaliação esperada e habilitada.
guard_subscription() {
  local name state
  name=$(az account show --query name -o tsv); state=$(az account show --query state -o tsv)
  if [[ "$name" != "$EXPECTED_SUBSCRIPTION" || "$state" != "Enabled" ]]; then
    echo "Assinatura ativa ('$name', $state) não é a '$EXPECTED_SUBSCRIPTION' habilitada. Abortando." >&2; exit 1
  fi
}

tags_args() {
  echo "projeto=dio-azure-databricks ambiente=dev dono=${TAG_DONO} centro-de-custo=${TAG_CENTRO_CUSTO} desafio=${TAG_DESAFIO} criado-via=bicep expira-em=${TAG_EXPIRA_EM}"
}

# Remove GUIDs, e-mails e o domínio do diretório de qualquer texto antes de gravar evidência versionada.
sanitize() {
  sed -E -e 's/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx/g' \
         -e 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/usuario@****/g' \
         -e 's/[A-Za-z0-9-]+\.onmicrosoft\.com/********.onmicrosoft.com/g' \
         -e 's#/subscriptions/[^/" ]+#/subscriptions/<sub>#g'
}

factory_id() { echo "/subscriptions/$(az account show --query id -o tsv)/resourceGroups/$RG/providers/Microsoft.DataFactory/factories/$1"; }

# Python: o "python" do PATH no Windows é o alias da Microsoft Store; usa o venv do projeto.
if [[ -x "$REPO_ROOT/tools/.venv/Scripts/python.exe" ]]; then PY="$REPO_ROOT/tools/.venv/Scripts/python.exe"
elif command -v python3 >/dev/null; then PY=python3; else PY=python; fi

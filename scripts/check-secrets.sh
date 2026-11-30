#!/usr/bin/env bash
# Checagem antes de cada push: procura GUID, e-mail, domínio *.onmicrosoft.com, URL real do workspace
# Databricks e padrões de token (PAT do Databricks, PAT do Azure DevOps, GitHub, JWT, chaves de storage)
# no conteúdo STAGED (git diff --cached) e nos arquivos rastreados. Sai com erro se achar algo.
# Uso: bash scripts/check-secrets.sh
# Herdado dos Desafios 2 e 3 (GUID, e-mail, tenant, tokens, URL de workspace Databricks, PAT do Azure DevOps).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

GUID='[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}'
EMAIL='[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'
TENANT='[A-Za-z0-9-]+\.onmicrosoft\.com'
WORKSPACE='adb-[0-9]{6,}\.[0-9]+\.azuredatabricks\.net'
TOKEN='(dapi[0-9a-f]{32}|dose[0-9a-f]{32}|gh[pousr]_[A-Za-z0-9]{20,}|eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}|AccountKey=|SharedAccessSignature=|sig=[A-Za-z0-9%]{20,}|\b[a-z2-7]{52}\b|\b[A-Za-z0-9]{76}AZDO[A-Za-z0-9]{4}\b)'
# Exceções legítimas: placeholder zerado/mascarado e o e-mail genérico da atribuição de commit.
# 499b84ac-...: ID público do aplicativo "Azure DevOps" no Entra (igual para todos os tenants), não é segredo.
# ba92f5b4-... e 673868aa-...: IDs públicos dos papéis Storage Blob Data Contributor e Data Factory Contributor.
ALLOW='(499b84ac-1321-427f-aa17-267ca6975798|ba92f5b4-2d11-453d-a403-e96b0029c9fe|673868aa-7521-48a0-acc6-0f60742d39f5|00000000-0000-0000-0000-000000000000|xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx|noreply@anthropic\.com|usuario@\*\*\*\*|users\.noreply\.github\.com)'

found=0
check() {
  local label="$1" pattern="$2" source="$3" hits
  hits=$(printf '%s' "$source" | grep -nEo "$pattern" | grep -vE "$ALLOW" || true)
  if [[ -n "$hits" ]]; then
    echo "ALERTA [$label]:"; echo "$hits" | sed -E 's/(.{0,6}).*/\1…(ocultado)/' | head -20
    found=1
  fi
}

# O "+" do diff é removido: senão "+@pytest.mark..." parece um e-mail (falso positivo visto no Desafio 3).
staged=$(git diff --cached -U0 -- . ":!scripts/check-secrets.sh" | grep -E '^\+' | grep -vE '^\+\+\+' | sed 's/^+//' || true)
# grep -I ignora binários (PNGs); prints são conferidos visualmente e por OCR (tools/screenshots/verify.py).
# Exportações HTML do Databricks embutem o notebook em base64/URL-encoded: também são varridas.
tracked=$(git ls-files -z -- . ":!scripts/check-secrets.sh" | xargs -0 grep -Ih "" 2>/dev/null || true)

for src_name in staged tracked; do
  src="${!src_name}"
  check "$src_name/GUID" "$GUID" "$src"
  check "$src_name/e-mail" "$EMAIL" "$src"
  check "$src_name/tenant" "$TENANT" "$src"
  check "$src_name/workspace" "$WORKSPACE" "$src"
  check "$src_name/token" "$TOKEN" "$src"
done

# Arquivos que nunca podem ser rastreados
if git ls-files | grep -iE '((^|/)Prompt[0-9]?\.md$|PROMPT-PRINTS\.md|data/out/|\.local\.json$|(^|/)\.env$|ArmTemplate/|node_modules/)'; then
  echo "ALERTA: arquivo proibido rastreado (ver acima)"; found=1
fi

if [[ $found -eq 0 ]]; then
  echo "check-secrets: nenhum GUID, e-mail, tenant, URL de workspace ou token encontrado. OK para push."
else
  echo "check-secrets: REPROVADO. Corrija antes do push."; exit 1
fi

#!/usr/bin/env bash
# Publica a main do Azure Repos no GitHub (repositório público) com o e-mail pessoal trocado pelo noreply do GitHub.
#
# Por quê: os merges de PR feitos pelo Azure DevOps e os commits feitos pelo Git folder do Databricks saem com o
# e-mail da conta Microsoft como autor/committer. No Azure Repos (privado) isso é normal; no GitHub (público) não.
# O e-mail a trocar é lido em tempo de execução (az account show) e nunca fica gravado no repositório.
#
# A reescrita é determinística (preserva datas, mensagens e árvores), então rodar de novo gera os mesmos SHAs para
# os mesmos commits e o push seguinte é fast-forward. Só a primeira publicação depois de um vazamento precisa de força.
#
# Uso: bash scripts/publicar-github.sh [--forcar]
set -euo pipefail
cd "$(dirname "$0")/.."
bash scripts/check-secrets.sh >/dev/null || { echo "check-secrets reprovou; nada foi publicado" >&2; exit 1; }
bash scripts/git-azure.sh fetch azure --prune >/dev/null 2>&1

PESSOAL=$(az account show --query user.name -o tsv)
NOREPLY=$(git config user.email)          # noreply do GitHub, configurado só neste repositório
NOME=$(git config user.name)
RAMO="publicar-github-tmp"   # não usar TMP: é a pasta temporária do Windows

git branch -f "$RAMO" azure/main
export PESSOAL NOREPLY NOME
FILTER_BRANCH_SQUELCH_WARNING=1 git filter-branch -f --env-filter '
  if [ "$GIT_AUTHOR_EMAIL" = "$PESSOAL" ]; then GIT_AUTHOR_EMAIL="$NOREPLY"; GIT_AUTHOR_NAME="$NOME"; fi
  if [ "$GIT_COMMITTER_EMAIL" = "$PESSOAL" ]; then GIT_COMMITTER_EMAIL="$NOREPLY"; GIT_COMMITTER_NAME="$NOME"; fi
  # o Databricks usa o e-mail também como nome
  if [ "$GIT_AUTHOR_NAME" = "$PESSOAL" ]; then GIT_AUTHOR_NAME="$NOME"; fi
  if [ "$GIT_COMMITTER_NAME" = "$PESSOAL" ]; then GIT_COMMITTER_NAME="$NOME"; fi
' --tree-filter '
  # Desafio 4: a importação do ADF Studio grava principalId e tenantId da identidade gerenciada em
  # adf/factory/*.json. A main atual já não tem esse bloco, mas o commit da importação, no histórico, tem.
  # No espelho público, todo GUID desses arquivos vira o GUID zerado (determinístico: mesmos SHAs sempre).
  for f in adf/factory/*.json; do
    [ -f "$f" ] && sed -i -E "s/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/00000000-0000-0000-0000-000000000000/g" "$f"
  done
  true
' "$RAMO" >/dev/null

# confere: nenhum commit da branch publicada pode ter o e-mail pessoal
if git log "$RAMO" --format='%ae%n%ce%n%an%n%cn' | grep -qiF "$PESSOAL"; then
  echo "reescrita incompleta; nada foi publicado" >&2; exit 1
fi
# confere: nenhum GUID (fora os públicos/zerados) em nenhuma versão de nenhum arquivo do histórico publicado
if git log -p "$RAMO" | grep -E '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}' \
     | grep -qvE '00000000-0000-0000-0000-000000000000|499b84ac-1321-427f-aa17-267ca6975798|ba92f5b4-2d11-453d-a403-e96b0029c9fe|673868aa-7521-48a0-acc6-0f60742d39f5|xxxxxxxx-xxxx'; then
  echo "histórico ainda tem GUID; nada foi publicado" >&2; exit 1
fi
FORCA=""; [[ "${1:-}" == "--forcar" ]] && FORCA="--force-with-lease"
git push $FORCA origin "$RAMO:main"
git update-ref -d refs/original/refs/heads/"$RAMO" 2>/dev/null || true
git branch -D "$RAMO" >/dev/null
echo "GitHub atualizado a partir de azure/main (e-mails pessoais trocados pelo noreply)"

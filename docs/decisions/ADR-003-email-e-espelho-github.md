# ADR-003 — E-mail pessoal nos commits e o espelho no GitHub

- **Data:** 30/11/2026
- **Status:** aceito

## Problema

No Desafio 3, commits feitos pela interface (Git folder do Databricks e merges de PR no Azure DevOps) gravaram o e-mail da minha conta Microsoft como autor, e ele foi parar no GitHub público. Aqui o mesmo acontece por construção: **todo "Salvar" no ADF Studio é um commit com a minha identidade Microsoft**, e todo merge de PR também.

## Decisão

1. O **Azure Repos** (privado) fica com o histórico original. É o "repositório da empresa"; lá o e-mail corporativo no commit é o esperado.
2. O **GitHub** recebe só a `main` do Azure Repos passada pelo [scripts/publicar-github.sh](../../scripts/publicar-github.sh) (herdado do Desafio 3): `git filter-branch` troca o e-mail pessoal, lido do `az` em tempo de execução, pelo noreply do GitHub, e o script se recusa a publicar se sobrar algum.
3. A reescrita é determinística (mesmas datas, mensagens e árvores geram os mesmos SHAs), então cada publicação seguinte é fast-forward.
4. Depois de publicar, confiro num **clone novo** do GitHub com `git log --format='%ae %ce %an %cn'`. Só conta como publicado depois dessa conferência.
5. Nunca `git push origin` direto, nem `git push --mirror` do Azure Repos para o GitHub.

## Conteúdo além do e-mail

Os JSONs que o Studio grava em `adf/` foram conferidos pelo `check-secrets` antes de cada publicação (GUID, e-mail, domínio do diretório). Se algum artefato trouxer identificador do ambiente, a correção é na `main` do Azure Repos, por PR, nunca só no GitHub.

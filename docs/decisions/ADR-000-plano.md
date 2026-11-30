# ADR-000 — Plano do Desafio 4 (ADF + Azure DevOps)

- **Data:** 30/11/2026
- **Status:** aceito

## Diagnóstico (fase 0)

| Item | Situação |
|---|---|
| Assinatura | `Azure subscription 1`, `Enabled`, avaliação gratuita com limite de gastos |
| Ferramentas | Azure CLI 2.93 (Bicep 0.49), GitHub CLI logado como `gorc-supply`, Node 26, Git 2.56, Python 3.12 (fora do PATH: uso `tools/.venv`), Tesseract |
| Azure DevOps | organização `gorc-supply` ligada ao diretório; REST aceita o token Entra do `az` (sem PAT); licença Basic; pool `Default` sem agente |
| Sobras no Azure | só o `budget-dio-dbx-sub-glb-000` (R$ 25) e grupos de sistema (`NetworkWatcherRG`, `VisualStudioOnline-…`) |
| PowerShell Core / módulos Az | **não instalados** no PC (o script de exemplo da Microsoft precisa dos dois; ver ADR-002) |

O que reaproveito dos desafios anteriores: padrão de nomes e tags (Desafio 1), `generate.py` com semente 2026 e o desenho raw → bronze (Desafio 2), `check-secrets`, `git-azure.sh`, `publicar-github.sh`, `tools/azdo.py`, o instalador do agente self-hosted e a automação de prints por CDP (Desafio 3).

## Nomes

Mesmo padrão da série, sequencial `004`. O factory de produção é o único recurso com `prd` no nome: é um "prd de laboratório", criado e apagado no mesmo dia.

| Recurso | Nome |
|---|---|
| Grupo de recursos | `rg-dio-dbx-dev-brs-004` |
| Storage ADLS Gen2 | `stdiodbxdevbrs004` (contêineres `raw` e `bronze`) |
| Data Factory com Git | `adf-dio-dbx-dev-brs-004` |
| Data Factory de destino do CD | `adf-dio-dbx-prd-brs-004` |
| Identidade da service connection | `id-dio-dbx-cicd-brs-004` (managed identity atribuída pelo usuário, dentro do grupo) |
| Budget do grupo | `budget-dio-dbx-dev-brs-004` (R$ 15) |
| Projeto / repositório no Azure DevOps | `dio-data-factory` / `adf-almoxarifado` |
| Pipeline do Azure Pipelines | `adf-almoxarifado-ci-cd` |
| Service connection | `sc-arm-dio-dbx-004` |
| GitHub | `gorc-supply/dio-azure-databricks-04-adf-devops` |

## Sequência

1. Repositório local (este diretório) com remotes `azure` (Azure Repos, fonte da verdade) e `origin` (GitHub, só por `scripts/publicar-github.sh`).
2. Projeto e repo no Azure DevOps por REST; branch `main` com README, `adf/arm-template-parameters-definition.json`, `pipelines/` e `docs/`. Pipeline YAML e política da `main` (PR, 1 revisor, validação de build).
3. Bicep com `validate` e `what-if`: storage, os dois factories (o `dev` **sem Git**), managed identity, RBAC e budget. Dados do `generate.py` no `raw`.
4. Artefatos implantados no `dev` em modo live pela CLI (o "factory legado"). Uma execução do `pl_master` para provar que funcionam.
5. ADF Studio: Gerenciar → Configuração do Git, importando os recursos para uma branch nova (`import/factory-legado`), porque a `main` só aceita PR. PR 1 com o CI. Print da aba Git do assistente de criação, sem criar.
6. No Studio: branch `feature/ajuste-bronze`, mudança real no `pl_raw_para_bronze`, salvar (commit), PR 2, CI verde, aprovação, merge.
7. Esteira: CI (validate + export com `@microsoft/azure-data-factory-utilities`) e CD (parar gatilhos, implantar o ARM no `prd`, religar gatilhos). Uma execução do `pl_master` no `prd`.
8. Documentação, fechamento da série, prints, publicação segura, limpeza e relatório.

## Orçamento de execuções do ADF (teto: 8)

Conto **toda** execução de pipeline, inclusive as filhas: cada `pl_master` gera 3 execuções (master, `pl_raw_para_bronze` e `pl_demo_wait`). Plano: 1 `pl_master` no `dev` + 1 no `prd` = **6**. Sobram 2 para um eventual reparo. O gatilho agendado nunca é ligado.

## Riscos e plano B

| Risco | Plano B |
|---|---|
| ADF Studio não lista a organização com a conta do Outlook | `dbxadmin` com licença Basic (ADR) ou `az datafactory configure-factory-repo` depois de 3 tentativas |
| Service connection com workload identity falhar 3 vezes | CI funcionando e o estágio de CD pronto no YAML, desativado, com pendência |
| Paralelismo hospedado indisponível | agente self-hosted no PC, registrado com token Entra (como no Desafio 3) |
| E-mail pessoal nos commits feitos pelo Studio e nos merges | Azure Repos fica com o original; GitHub só via `publicar-github.sh` + conferência num clone novo |

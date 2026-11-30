# ADR-001 — Azure DevOps: projeto, repositório, política da `main` e agente

- **Data:** 30/11/2026
- **Status:** aceito

## Projeto e repositório

- Projeto **`dio-data-factory`** na organização `gorc-supply` (ligada ao Diretório Padrão desde o Desafio 3), privado, Git, processo Basic. Criado pela REST com o token Entra do `az` ([tools/azdo.py](../../tools/azdo.py) `projeto`), sem PAT.
- O Azure DevOps cria um repositório com o nome do projeto. Em vez de manter dois, renomeei esse repositório para **`adf-almoxarifado`**.
- O Azure Repos é a fonte da verdade e fica com o histórico original (inclusive commits do Studio com o meu e-mail). O GitHub recebe uma cópia reescrita ([ADR-003](ADR-003-email-e-espelho-github.md)).

## Política da `main`

| Regra | Decisão |
|---|---|
| Revisores mínimos | 1, com **"o autor pode aprovar"** (`creatorVoteCounts = true`) e voto zerado a cada push novo |
| Validação de build | pipeline `adf-almoxarifado-ci-cd`, bloqueante, com filtro de caminho `/adf/*`, `/pipelines/*`, `/build/*` |

Sou o único membro do projeto. Exigir revisor diferente do autor travaria todos os PRs, e adicionar uma segunda pessoa só para aprovar seria teatro. Preferi deixar a regra de 1 aprovação ligada (o PR continua precisando de um voto explícito, que fica no histórico) e registrar aqui que, em equipe, `creatorVoteCounts` vira `false`.

O filtro de caminho existe porque PR só de documentação não mexe no factory e não precisa gastar um ciclo do agente validando ARM.

## Agente

Organização nova sem paralelismo hospedado gratuito (mesmo cenário do Desafio 3). O agente `agente-pc-dio` roda no meu PC, pool `Default`, em modo interativo (`run.cmd`), só durante a sessão. O registro usou token Entra de curta duração em `VSTS_AGENT_INPUT_TOKEN`, apagado em seguida ([scripts/agente/instalar-agente.ps1](../../scripts/agente/instalar-agente.ps1)). A cópia do Python para o cache de ferramentas, que o Desafio 3 precisava, virou opcional (`-ComPython`): esta esteira usa Node, e o `UseNode@1` baixa o Node 20 sozinho.

## Branch de importação

A `main` já nasce protegida, então o ADF Studio não consegue gravar nela direto. Na integração "após a criação", importei os recursos do factory legado para uma branch nova (`import/factory-legado`) e levei para a `main` por PR, com o CI validando. É o caminho que o Learn descreve para repositórios que não aceitam commit direto na collaboration branch.

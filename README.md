# Azure Data Factory versionado no Azure DevOps: Git, branches e CI/CD

DIO · Azure Databricks · Desafio 4 (último da série)

> **In English.** Final project of my DIO Azure Databricks series. I took a "legacy" Azure Data Factory (pipelines published straight to live mode, no source control), connected it to Azure Repos from ADF Studio importing the existing resources, and moved all further work to feature branches, pull requests and an Azure Pipelines YAML. CI validates every resource and exports the ARM template with the `@microsoft/azure-data-factory-utilities` npm package (automated publishing, no `adf_publish` branch, Studio publish button disabled). CD deploys that template to a production factory through a workload identity federation service connection (no secrets), stopping and restarting triggers around the deployment. The same template serves dev and prd with different parameter files. Everything ran on a free trial with a self-hosted agent, used 6 of the 8 pipeline runs I allowed myself, and was torn down the same day.

> **Status (30/11/2026):** tudo implantado, executado (6 de 8 execuções), documentado e apagado no mesmo dia. Faltam o custo medido, que o Cost Management publica no dia seguinte, e um print do portal. Detalhes em [PENDENCIAS.md](PENDENCIAS.md).

Os três anteriores: [1 · custos](https://github.com/gorc-supply/dio-azure-databricks-01-adf-custos) · [2 · redundância](https://github.com/gorc-supply/dio-azure-databricks-02-adf-redundancia) · [3 · notebooks e DevOps](https://github.com/gorc-supply/dio-azure-databricks-03-notebooks-devops). A lista completa está no fim.

## O desafio e o fechamento da série

A DIO pediu para integrar o Azure Data Factory ao Azure DevOps para ter versionamento, controle de mudanças e backup automático dos pipelines: criar organização e projeto, configurar o repositório Git, definir branches, ligar o Data Factory direto no repositório, mostrar as duas formas de fazer isso (durante ou depois da criação do factory), navegar pelos arquivos versionados e deixar a esteira pronta para CI/CD.

Eu fui um passo além do "pronta": a esteira roda. No Desafio 2 eu publicava o factory direto, no modo live, por script. Aqui o mesmo tipo de factory nasce assim, "legado", e eu faço a migração que uma equipe faria na vida real: ligar ao Git sem perder nada do que já estava publicado, passar a mudar só por PR e deixar a produção receber só o que a esteira entrega.

O cenário continua o mesmo ERP fictício de almoxarifado da série: os arquivos `.txt` de materiais, fornecedores, pedidos de compra e movimentos de estoque, gerados pelo `generate.py` do Desafio 2 (mesma semente, mesmas 11.385 linhas), vão para o contêiner `raw` e são copiados para a `bronze` padronizados. Sem SQL e sem Integration Runtime auto-hospedado desta vez, porque o foco é o ciclo de vida dos artefatos, não a origem dos dados.

## Arquitetura

```mermaid
flowchart LR
    subgraph DEV["Desenvolvimento"]
        STUDIO["ADF Studio<br/>adf-...-dev<br/>(Git ligado, Publicar desabilitado)"]
    end
    subgraph ADO["Azure DevOps · gorc-supply/dio-data-factory"]
        FEAT["feature/ajuste-bronze"]
        MAIN["main<br/>(collaboration branch,<br/>só aceita PR)"]
        PR{{"PR<br/>1 aprovação + CI"}}
        subgraph PIPE["Azure Pipelines · agente self-hosted"]
            CI["CI<br/>validate + export ARM<br/>(azure-data-factory-utilities)"]
            CD["CD<br/>pré: parar gatilhos<br/>ARM + parâmetros prd<br/>pós: religar gatilhos"]
        end
    end
    subgraph AZ["Azure · rg-dio-dbx-dev-brs-004"]
        PRD["adf-...-prd<br/>(sem Git, só recebe deploy)"]
        LAKE[("ADLS Gen2<br/>raw → bronze")]
    end
    GH["GitHub (espelho público,<br/>e-mails reescritos)"]

    STUDIO -- "Salvar = commit" --> FEAT --> PR --> MAIN
    PR -. "build validation" .-> CI
    MAIN --> CI --> CD
    CD -- "service connection<br/>workload identity federation" --> PRD
    STUDIO --- LAKE
    PRD --- LAKE
    MAIN -- "publicar-github.sh" --> GH
```

| Recurso | Nome | Papel |
|---|---|---|
| Grupo de recursos | `rg-dio-dbx-dev-brs-004` | tudo do desafio, com tags `desafio = 04` e `expira-em` |
| Storage ADLS Gen2 | `stdiodbxdevbrs004` | contêineres `raw` e `bronze`, chave compartilhada desligada |
| Data Factory | `adf-dio-dbx-dev-brs-004` | desenvolvimento, ligado ao Git |
| Data Factory | `adf-dio-dbx-prd-brs-004` | produção de laboratório, sem Git, só recebe o CD |
| Managed identity | `id-dio-dbx-cicd-brs-004` | identidade da service connection (Data Factory Contributor só no grupo) |
| Budget | `budget-dio-dbx-dev-brs-004` | R$ 15, alertas em 50/80/100% |

Toda a infraestrutura está em [infra/bicep/main.bicep](infra/bicep/main.bicep), implantada com `validate` e `what-if` antes ([scripts/02_infra.sh](scripts/02_infra.sh)).

## Passo a passo

### 1. Organização, projeto, repositório e branches

A organização `gorc-supply` já existia desde o Desafio 3, ligada ao diretório do Azure, o que me deixa usar o token Entra do `az login` na API REST e no `git push` sem criar nenhum PAT. O projeto `dio-data-factory` (privado, Git) e o repositório `adf-almoxarifado` foram criados por REST ([tools/azdo.py](tools/azdo.py)). O repositório guarda bem mais do que o factory: `adf/` é a pasta raiz dos artefatos do Data Factory, `pipelines/` tem a esteira, `infra/` o Bicep e `docs/` as decisões.

![Projeto no Azure DevOps](images/01-devops-projeto.png)

![Repositório com a pasta adf](images/02-repo-estrutura.png)

A `main` é a collaboration branch e só aceita PR: uma aprovação (eu posso aprovar o meu, porque sou o único no projeto, e isso está registrado no [ADR-001](docs/decisions/ADR-001-azure-devops-e-branches.md)) e o CI do ADF verde. A estratégia completa está em [docs/branches.md](docs/branches.md).

![Política da main](images/03-politica-branch.png)

### 2. O factory "legado" e a integração depois da criação

O factory `dev` nasceu sem Git. Implantei os sete artefatos direto no modo publicado ([scripts/04_adf_live.sh](scripts/04_adf_live.sh)): o linked service do lake por identidade gerenciada, dois datasets parametrizados, o `pl_raw_para_bronze`, o `pl_demo_wait` do Desafio 1, o `pl_master` que confere com `Get Metadata` se o raw está completo antes de copiar, e um gatilho diário criado parado. Repare no canto superior esquerdo: "Data Factory", o modo live, e o botão "Publish all".

![Factory dev antes do Git](images/04-adf-sem-git.png)

Depois liguei o Git pelo Studio, em Manage → Git configuration: Azure DevOps Git, o Diretório Padrão (a conta pessoal funcionou, não precisei do usuário plano B), organização, projeto, repositório, `main` como collaboration branch, `adf_publish` como branch de publicação (que nunca chega a existir), pasta raiz `/adf` e a opção de importar os recursos existentes.

![Painel de configuração do Git](images/05-configurar-git.png)

A `main` recusava push direto, então a importação foi para uma branch nova, `import/factory-legado`, e chegou na `main` pelo PR 4, com o CI validando. Antes do PR, tirei do arquivo `adf/factory/*.json` o bloco da identidade gerenciada, que trazia o ID do tenant: o Studio não precisa dele e ele não pode chegar ao GitHub.

![Importar recursos existentes](images/06-importar-recursos.png)

Com o Git ligado, o Studio passa a mostrar a branch ativa, o menu de branches com "New branch" e "Create pull request", e o botão Publish fica cinza: desabilitei na edição da configuração Git, porque quem publica agora é a esteira.

![Git ligado no Studio](images/07-git-ligado.png)

### 3. A integração durante a criação

O outro caminho é já criar o factory com o Git configurado. No portal, é a aba Git configuration do assistente; no Bicep, o bloco `repoConfiguration` ([infra/bicep/main.bicep](infra/bicep/main.bicep)), que deixei atrás de um parâmetro desligado. É o caminho certo para factory novo, sem nada publicado. O "depois" serve para o que já existe e precisa ser importado. Os detalhes e as boas práticas estão em [docs/integracao-git.md](docs/integracao-git.md).

<!-- ATUALIZAR: print 08-assistente-criacao-git.png pendente --> O print da aba Git configuration do assistente do portal ficou pendente: no dia, o portal carregava só a barra superior nos navegadores de automação (três tentativas, em sessão temporária e no perfil da série), enquanto o ADF Studio e o Azure DevOps funcionavam. O bloco equivalente em Bicep está acima e no arquivo.

### 4. Uma mudança de verdade: feature → commit → PR → main

No Studio criei a branch `feature/ajuste-bronze` e acrescentei uma coluna de linhagem, `_carregado_em_utc`, nas colunas adicionais da Copy do `pl_raw_para_bronze`. Hoje a bronze diz de qual lote e de qual arquivo veio cada linha; com essa coluna ela diz também quando chegou, sem depender do log do ADF. No modo Git, "Salvar" é um commit na branch atual.

![Studio na feature branch](images/09-feature-branch.png)

![Commit do Studio no histórico](images/10-commit-repo.png)

O diff mostra exatamente as oito linhas da coluna nova e a descrição da atividade. É isso que o revisor aprova.

![Diff do JSON do pipeline](images/11-diff-json.png)

O PR 5 rodou o CI do ADF pela política da `main`, recebeu a aprovação e foi concluído. O merge disparou a esteira completa.

![PR concluído com o CI verde](images/12-pull-request.png)

### 5. Esteira de CI/CD

[pipelines/azure-pipelines-adf.yml](pipelines/azure-pipelines-adf.yml), no agente self-hosted do meu PC:

- **CI** (em PR, pela política, e em merge na `main`): Node 20, `@microsoft/azure-data-factory-utilities` com `validate` (todos os recursos, o mesmo "Validate all" do Studio) e `export` (o ARM template do factory). O template vira artefato do pipeline. O pacote não chama o Azure, então o CI não usa credencial nenhuma.
- **CD** (só na `main`): a service connection `sc-arm-dio-dbx-004` usa **workload identity federation**, com uma managed identity que só tem Data Factory Contributor no grupo de recursos. Não existe segredo. Pré-implantação para os gatilhos ligados, implantação do ARM no `prd` com [os parâmetros de produção](pipelines/parametros/prd.parameters.json) e pós-implantação que religa só o que o template marca como `Started`. O gatilho diário está `Stopped` no Git, então continua parado de propósito.

A primeira execução completa (CI + CD) passou de primeira, no merge do PR 4; a segunda levou a mudança do PR 5 para o `prd`.

![Esteira com CI e CD verdes](images/14-pipeline-ci-cd.png)

No log da pós-implantação dá para ver o login da tarefa por token federado (sem segredo, IDs mascarados) e a decisão sobre o gatilho:

![Pós-implantação: o gatilho fica parado](images/14b-cd-gatilhos.png)

### 6. Produção

O `prd` nunca foi editado à mão. Tudo o que tem veio do CD. Rodei o `pl_master` uma vez nele: o `Get Metadata` encontrou as quatro tabelas no raw, a cópia gravou a bronze já com `_carregado_em_utc` e o `pl_demo_wait` fechou o lote.

![Factory prd com o pl_master executado](images/15-adf-prd.png)

## Arquivos versionados

![Árvore de arquivos do adf](images/13-arvore-arquivos.png)

| Pasta | O que guarda | Exemplo |
|---|---|---|
| `adf/pipeline/` | um JSON por pipeline: atividades, dependências, parâmetros e variáveis | `pl_master.json` |
| `adf/dataset/` | um JSON por dataset: formato, local (contêiner, pasta, arquivo) e parâmetros | `ds_lake_arquivo.json` |
| `adf/linkedService/` | conexões. Segredo nunca vem para cá: ou é Key Vault, ou identidade gerenciada (o meu caso) | `ls_adls_lake.json` |
| `adf/trigger/` | gatilhos, com o estado (`runtimeState`) | `tr_diario_0600.json` |
| `adf/factory/` | propriedades do factory (parâmetros globais, por exemplo) | `adf-dio-dbx-dev-brs-004.json` |
| `adf/` (raiz) | `arm-template-parameters-definition.json`: o que vira parâmetro no ARM exportado | |

Para ler um JSON de pipeline, eu procuro três coisas: `parameters` (o que entra), `activities` com o `dependsOn` de cada uma (a ordem e as condições: `Succeeded`, `Failed`, `Completed`) e as expressões `@...` (o que é calculado em tempo de execução). No `pl_master`, por exemplo, o `if_raw_completo` depende do `gm_pasta_raw` e avalia `@and(activity('gm_pasta_raw').output.exists, greaterOrEquals(length(...childItems), pipeline().parameters.pMinimoTabelas))`. Lido assim, o JSON vira quase uma ficha de processo.

## Publicação manual (`adf_publish`) × publicação automatizada

No modo antigo, alguém abre o Studio na collaboration branch e clica em Publicar. O Studio valida, publica no factory `dev` e grava o ARM na `adf_publish`, de onde um release leva para os outros ambientes. Funciona, mas depende de uma pessoa clicar, e o que está na `adf_publish` é o que estava na tela dela naquele momento.

Na publicação automatizada, o mesmo "validar tudo + exportar ARM" roda no CI a partir da `main`, sempre igual. Não existe `adf_publish`, o botão Publicar fica desabilitado (senão alguém sobrescreve o que a esteira implantou) e o artefato do pipeline é o pacote de liberação. O Learn diz que os dois modelos são suportados; eu escolhi o automatizado porque é o que elimina o passo manual ([ADR-002](docs/decisions/ADR-002-esteira-ci-cd.md)).

## Backup, auditoria e ambientes padronizados

**Backup.** O `prd` é a prova: ele foi criado vazio pelo Bicep e tudo o que tem hoje saiu do repositório pela esteira. Se o factory for apagado, recriá-lo é rodar o Bicep e a esteira de novo. A limpeza deste desafio faz exatamente isso: apaga os dois factories, e o que importa continua no Azure Repos.

**Auditoria.** Cada mudança tem autor, data, mensagem e diff no histórico; cada entrada na `main` tem um PR com quem aprovou e o resultado do CI. Os commits feitos pelo Studio saem como "Updating pipeline: pl_raw_para_bronze", então o título do PR é onde eu conto o porquê.

**Ambientes padronizados.** Um template ARM, dois arquivos de parâmetros. A URL do storage vem do template padrão de parametrização do ADF; os contêineres viraram parâmetros por um arquivo de parametrização customizada (`adf/arm-template-parameters-definition.json`). No laboratório os dois ambientes apontam para o mesmo storage (regra de custo); numa empresa, só o arquivo do `prd` mudaria.

## Identidade e e-mail

No Desafio 3, commits feitos pela interface gravaram o e-mail da minha conta Microsoft e ele vazou para o GitHub. Aqui isso acontece por construção: cada "Salvar" no Studio e cada merge de PR leva a minha identidade Microsoft. A decisão ([ADR-003](docs/decisions/ADR-003-email-e-espelho-github.md)) foi separar os dois mundos. O Azure Repos, privado, fica com o histórico original. O GitHub recebe só a `main` passada pelo [scripts/publicar-github.sh](scripts/publicar-github.sh), que troca o e-mail pessoal pelo noreply do GitHub, se recusa a publicar se sobrar algum e gera sempre os mesmos SHAs. Depois de cada publicação eu confiro num clone novo. O mesmo cuidado vale para conteúdo: a importação gravou o tenant ID no arquivo do factory, e eu o removi antes do primeiro PR.

## Custos

<!-- ATUALIZAR --> O custo real sai no Cost Management no dia seguinte (filtro pela tag `desafio = 04`). A estimativa pelo preço de varejo é de **até ~R$ 0,75**, quase tudo movimentação de dados das cópias; o detalhe está em [docs/custos.md](docs/custos.md). Usei 6 das 8 execuções de pipeline que me permiti: duas se perderam num erro meu (`quoteAllText: false`, que a Copy não aceita), e em vez de repetir o `pl_master` inteiro eu rodei só o pipeline que tinha falhado. O Azure DevOps não custou nada (agente self-hosted, licença Basic).

## Insights

O que mais me marcou foi perceber que eu já conhecia esse processo com outro nome. Na engenharia de produto, uma BOM não muda porque alguém editou a planilha: muda por uma solicitação de alteração de engenharia, com número de revisão, quem pediu, quem aprovou e a data em que passa a valer. O Git faz o papel do controle de revisão, e o diff do JSON é o "de/para" da alteração. O PR é a aprovação da mudança, com o CI fazendo o que a qualidade faz numa liberação: confere se o que vai entrar está dentro da especificação antes de alguém assinar.

E o `prd` só recebendo da esteira é a liberação de lote. No almoxarifado, material em inspeção não vai para a linha porque alguém achou que estava bom; vai quando o lote é liberado e o sistema registra quem liberou. Factory de produção editado à mão é material usado sem liberação: pode até funcionar, mas ninguém consegue dizer depois de onde veio.

A parte técnica que eu não esperava: a importação do Git grava o tenant ID no arquivo do factory. Sem o `check-secrets` rodando antes de cada push, ele teria ido para o GitHub junto com o primeiro PR.

## Possibilidades

- **Ambiente `test`** entre `dev` e `prd`: o mesmo ARM com um terceiro arquivo de parâmetros, como mais um estágio do YAML.
- **Aprovação manual no CD**: trocar o job do CD por um `deployment` num *environment* `prd` com aprovação obrigatória, para o merge não ir sozinho para produção.
- **Testes de dados no CI**: rodar o `pl_master` num factory de teste com uma amostra e conferir contagens e colunas da bronze antes de liberar o PR.
- **Monitoramento**: o alerta de falha de pipeline do Desafio 2 e o budget por tag do Desafio 1 aplicados ao `prd`.
- **Script oficial de pré/pós-implantação** num agente com PowerShell Core, para também apagar do `prd` o que sair do Git.

## A série completa

| # | Projeto | O que ficou |
|---|---|---|
| 1 | [Data Factory com governança de custos](https://github.com/gorc-supply/dio-azure-databricks-01-adf-custos) | nomenclatura, tags, budget e limpeza no mesmo dia, a base de todos os outros |
| 2 | [Redundância de arquivos com Data Factory](https://github.com/gorc-supply/dio-azure-databricks-02-adf-redundancia) | SQL Server local → Data Lake raw/bronze com Integration Runtime e o gerador do ERP fictício |
| 3 | [Notebooks versionados, Databricks Assistant e CI/CD](https://github.com/gorc-supply/dio-azure-databricks-03-notebooks-devops) | bronze → silver → gold no Databricks, Git folder, PR e bundle por pipeline |
| 4 | **Este** | ADF ligado ao Azure Repos, PRs e publicação automatizada para produção |

## Como reproduzir

Pré-requisitos: Azure CLI logado na assinatura, Git Bash, Node 20+, Python 3.12, uma organização do Azure DevOps ligada ao mesmo diretório e um agente (ou paralelismo hospedado).

```bash
bash scripts/02_infra.sh                 # grupo, storage, factories, identidade, RBAC e budget (validate + what-if + deploy)
bash scripts/03_dados_raw.sh             # gera os .txt e sobe para o raw
bash scripts/04_adf_live.sh              # artefatos no live do dev (o "legado")
python tools/azdo.py projeto             # projeto e repositório
python tools/azdo.py pipeline && python tools/azdo.py policy && python tools/azdo.py sc
# ADF Studio: Manage → Git configuration (importar para uma branch) → PR → merge
python tools/azdo.py run                 # esteira na main
bash scripts/07_run_prd.sh               # uma execução do pl_master no prd
```

## Como limpar

```bash
bash scripts/99_limpeza.sh               # apaga o grupo (factories, storage, identidade e credencial federada),
                                         # a service connection, desliga o pipeline e a validação de PR
powershell -File scripts/agente/instalar-agente.ps1 -OrgUrl https://dev.azure.com/<org> -Remover
```

A organização, o projeto e o repositório ficam: são gratuitos e guardam o histórico de PRs e execuções. A esteira ficou só manual (`trigger: none`), porque os factories não existem mais.

A limpeza rodou no mesmo dia. O portal não carregava nos navegadores de automação naquela tarde, então o registro é a saída do próprio script:

![Limpeza](images/16-limpeza.png)

## Mais detalhes

[docs/decisions/](docs/decisions/) (ADRs 000 a 003) · [docs/branches.md](docs/branches.md) · [docs/integracao-git.md](docs/integracao-git.md) · [docs/custos.md](docs/custos.md) · [docs/referencias.md](docs/referencias.md) · [images/VERIFICACAO.md](images/VERIFICACAO.md) · [PENDENCIAS.md](PENDENCIAS.md)

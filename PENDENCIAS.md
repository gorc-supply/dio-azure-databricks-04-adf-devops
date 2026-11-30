# Pendências e estado final (30/11/2026)

## Status por fase

| Fase | Status | Observação |
|---|---|---|
| 0 · Diagnóstico e plano | ✅ | [ADR-000](docs/decisions/ADR-000-plano.md), [referências do Learn](docs/referencias.md) |
| 1 · Fundação | ✅ | repo local, `.gitignore` (Prompt4.md fora), ferramentas do Desafio 3, remotes `azure` e `origin` |
| 2 · Azure DevOps | ✅ | projeto `dio-data-factory`, repo `adf-almoxarifado`, pipeline, política da `main` (1 revisor + CI) |
| 3 · Infraestrutura | ✅ | Bicep com validate e what-if; storage, factories dev/prd, managed identity, RBAC, budget R$ 15, dados no raw |
| 4 · Factory "legado" | ✅ | 7 artefatos no live do dev; `pl_raw_para_bronze` validado depois de um erro meu (`quoteAllText`) |
| 5 · Git "após" + "durante" | ✅ / ⚠️ | integração pelo Studio com importação (PR 4), Publicar desabilitado; `repoConfiguration` no Bicep. **Print 08 pendente** |
| 6 · Feature → PR → main | ✅ | `feature/ajuste-bronze` criada e salva pelo Studio, PR 5 com CI verde, aprovado e concluído |
| 7 · CI/CD | ✅ | CI (validate + export) e CD (pré/ARM/pós, workload identity) verdes na 1ª tentativa; `pl_master` no prd com sucesso |
| 8 · Documentação e série | ✅ | README, ADRs 000–003, branches, integração Git, custos, portfólio; navegação nos READMEs 1–3 |
| 9 · Prints e publicação | ✅ | 16 prints (15 + 14b) verificados; GitHub só pelo script seguro, conferido em clone novo |
| 10 · Limpeza | ✅ | grupo apagado, service connection e credencial federada apagadas, agente removido, esteira só manual |
| 11 · Relatório | ✅ | este arquivo |

## Prints

| # | Print | Verificação |
|---|---|---|
| 01 | [devops-projeto](images/01-devops-projeto.png) | OK |
| 02 | [repo-estrutura](images/02-repo-estrutura.png) | OK |
| 03 | [politica-branch](images/03-politica-branch.png) | OK (montagem de duas partes da mesma página) |
| 04 | [adf-sem-git](images/04-adf-sem-git.png) | OK |
| 05 | [configurar-git](images/05-configurar-git.png) | OK |
| 06 | [importar-recursos](images/06-importar-recursos.png) | OK (recorte do painel) |
| 07 | [git-ligado](images/07-git-ligado.png) | OK |
| 08 | assistente-criacao-git | **pendente**: o portal não carregou o conteúdo nos navegadores de automação (3 tentativas) |
| 09 | [feature-branch](images/09-feature-branch.png) | OK |
| 10 | [commit-repo](images/10-commit-repo.png) | OK |
| 11 | [diff-json](images/11-diff-json.png) | OK |
| 12 | [pull-request](images/12-pull-request.png) | OK |
| 13 | [arvore-arquivos](images/13-arvore-arquivos.png) | OK |
| 14 | [pipeline-ci-cd](images/14-pipeline-ci-cd.png) + [14b cd-gatilhos](images/14b-cd-gatilhos.png) | OK |
| 15 | [adf-prd](images/15-adf-prd.png) | OK |
| 16 | [limpeza](images/16-limpeza.png) | OK (saída do terminal; o portal não carregava) |

Dados sensíveis: máscara no DOM antes de cada print (e-mail, GUIDs, tenant, domínio do diretório, assinatura, IDs de service connection, projeto, repo e identidade), OCR com Tesseract ([images/VERIFICACAO.md](images/VERIFICACAO.md)) e conferência a olho. Nenhum achado.

## E-mail nos commits do GitHub

Conferido em clones novos, depois da publicação:

| Repositório | Commits | E-mails de autor/committer | E-mail pessoal | Navegação da série |
|---|---|---|---|---|
| 04-adf-devops | todos (inclusive os do Studio e os merges de PR, reescritos) | só o noreply | 0 | — |
| 01-adf-custos | 16 | só o noreply | 0 | ✅ |
| 02-adf-redundancia | 10 | só o noreply | 0 | ✅ |
| 03-notebooks-devops | 28 | só o noreply | 0 | ✅ |

**Incidente corrigido:** a primeira publicação do Desafio 4 levou ao GitHub o commit original da importação do Studio, que tinha `principalId` e `tenantId` em `adf/factory/*.json` (a versão atual já estava limpa; o `check-secrets` olha a árvore, não o histórico). Ficou público por poucos minutos. Republiquei com o histórico sanitizado (`publicar-github.sh` agora zera esses GUIDs em todo o histórico e recusa publicar se sobrar algum GUID não público) e conferi: 0 ocorrências do tenant em `git log -p`.

## Execuções e crédito

- **Execuções de pipeline do ADF: 6 de 8.** 2 falharam no dev (erro meu no JSON), 1 de reparo no dev, 3 no prd (master + 2 filhas), todas verdes depois da correção. O gatilho nunca foi ligado.
- **Crédito estimado: até ~R$ 0,75** ([docs/custos.md](docs/custos.md)). Azure DevOps: R$ 0.

## Limpeza

| Onde | Estado |
|---|---|
| Azure | `rg-dio-dbx-dev-brs-004` apagado (2 factories, storage, managed identity com a credencial federada, atribuições de papel); `budget-dio-dbx-dev-brs-004` apagado; **`budget-dio-dbx-sub-glb-000` (R$ 25) mantido**; nenhum factory na assinatura; assinatura `Enabled` |
| Azure DevOps | organização, projeto `dio-data-factory` e repo `adf-almoxarifado` mantidos (histórico de PRs e execuções); service connection apagada; validação de PR desligada; pipeline só manual (`trigger: none`); pool `Default` sem agentes |
| PC | pasta do agente (`%LOCALAPPDATA%\dio-azp-agent`) apagada; navegadores fechados (as duas sessões temporárias foram descartadas); `tools/.venv` e `build/node_modules` ficam no projeto (ignorados pelo Git) |
| Segredos | nenhum PAT, nenhum segredo de service principal: tudo por token Entra de curta duração e workload identity |

## Pendências (para você)

1. **Custo real dos desafios 3 e 4** (amanhã, 01/12, ≈ 10 min). Portal → Gerenciamento de Custos → Análise de custo, escopo da assinatura, agrupar por tag `desafio`. Trocar a estimativa em [docs/custos.md](docs/custos.md) e no README (marcadores `<!-- ATUALIZAR -->`), e o mesmo no Desafio 3. Commit pela branch + PR no Azure Repos e `bash scripts/publicar-github.sh` em cada repo.
2. **Print 08** (opcional, ≈ 5 min, custo zero). No seu navegador: portal → Criar um recurso → Data Factory → aba **Configuração do Git** → deixe desmarcado "Configurar o Git mais tarde", escolha Azure DevOps, preencha `gorc-supply` / `dio-data-factory` / `adf-almoxarifado` / `main` / `/adf` e **não clique em Criar**. Salve como `images/08-assistente-criacao-git.png`, rode `tools/.venv/Scripts/python.exe tools/screenshots/verify.py`, troque o comentário `<!-- ATUALIZAR: print 08 ... -->` do README pela imagem e publique pelo fluxo normal (branch → PR → `publicar-github.sh`).
3. **Cache do GitHub** (opcional, ≈ 5 min). Os commits da primeira publicação (com o tenant ID no histórico) podem continuar acessíveis por SHA no cache do GitHub. Para remover de vez: [suporte do GitHub](https://support.github.com/request), citando `gorc-supply/dio-azure-databricks-04-adf-devops` e pedindo a remoção de commits não referenciados.
4. **Revisar os READMEs** dos quatro repositórios no GitHub (≈ 15 min).
5. **Post de conclusão** no LinkedIn ([rascunho](docs/portfolio/linkedin-post.md)) e card do site ([texto](docs/portfolio/card-site.md)), depois do item 1.
6. **Entrega na DIO**: link https://github.com/gorc-supply/dio-azure-databricks-04-adf-devops no botão "entregar projeto".

## Decisões que tomei sozinho

- [ADR-000 · Plano, nomes e orçamento de execuções](docs/decisions/ADR-000-plano.md)
- [ADR-001 · Azure DevOps, política da main (autor pode aprovar), agente e branch de importação](docs/decisions/ADR-001-azure-devops-e-branches.md)
- [ADR-002 · Esteira: publicação automatizada, parametrização customizada, pré/pós com `az` em vez de PowerShell Core, managed identity no grupo](docs/decisions/ADR-002-esteira-ci-cd.md)
- [ADR-003 · E-mail pessoal e espelho no GitHub](docs/decisions/ADR-003-email-e-espelho-github.md)

## Links

- GitHub: https://github.com/gorc-supply/dio-azure-databricks-04-adf-devops
- Azure DevOps: https://dev.azure.com/gorc-supply/dio-data-factory (privado)

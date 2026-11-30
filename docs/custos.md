# Custos do Desafio 4

> Custo real: <!-- ATUALIZAR --> pendente. O Cost Management publica com atraso de horas; conferir em 01/12/2026 filtrando pela tag `desafio = 04` (ver [PENDENCIAS.md](../PENDENCIAS.md)).

## O que podia gastar

| Recurso | Cobrança | Observação |
|---|---|---|
| Data Factory `dev` e `prd` | por execução de atividade, por hora de movimentação de dados (DIU) e por hora de atividade de pipeline | factory parado não cobra nada; a integração Git e a esteira não custam no Azure |
| Storage ADLS Gen2 (LRS, Hot) | GB armazenado e operações | ~2,5 MB por algumas horas |
| Managed identity, RBAC, budget | grátis | |
| Azure DevOps (organização, Repos, Pipelines com agente self-hosted) | grátis | 1 job self-hosted e até 5 usuários Basic estão no plano gratuito |

## Execuções (teto de 8)

| # | Onde | Pipeline | Resultado |
|---|---|---|---|
| 1–2 | `dev` (live) | `pl_master` → `pl_raw_para_bronze` | falha: `quoteAllText: false` não é aceito pela Copy (erro meu no JSON) |
| 3 | `dev` (live) | `pl_raw_para_bronze` sozinho, depois da correção | sucesso (31 s) |
| 4–6 | `prd` (implantado pela esteira) | `pl_master` → `pl_raw_para_bronze` + `pl_demo_wait` | sucesso (59 s) |

Usei **6 de 8**. Depois da falha, em vez de rodar o `pl_master` inteiro de novo no `dev` (mais 3 execuções), rodei só o pipeline que tinha falhado: o `Get Metadata` e a condição do master já tinham passado na primeira tentativa.

## Estimativa (preço de varejo, BRL, Brazil South)

Preços em [evidencias/precos-retail-api.txt](../evidencias/precos-retail-api.txt):

| Medidor | Preço | Uso estimado | Valor |
|---|---|---|---|
| Orchestration Activity Run | R$ 5,38 / 1.000 | ~30 atividades | R$ 0,16 |
| Cloud Data Movement | R$ 1,34 / DIU-hora | 12 cópias × 2 DIU × 1 min (cobrança por minuto, arredondada para cima) | até R$ 0,54 |
| Pipeline Activity (Wait, Get Metadata…) | R$ 0,027 / hora | segundos | < R$ 0,01 |
| Storage | | MBs por horas | < R$ 0,01 |
| **Total** | | | **até ~R$ 0,75** |

É um teto: as cópias que falharam talvez nem cheguem a ser cobradas por um minuto inteiro.

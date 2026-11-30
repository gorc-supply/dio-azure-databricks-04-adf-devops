# Card para gorc-supply.github.io

**Título:** Azure Data Factory versionado: Git, PR e CI/CD com Azure DevOps

**Tags do card:** Azure Data Factory · Azure Repos · Azure Pipelines · ARM · Workload identity · CI/CD

**Texto (≈ 70 palavras):**

Último desafio da série DIO Azure Databricks. Um Data Factory "legado", publicado direto em produção, foi ligado ao Azure Repos com importação dos recursos e passou a mudar só por pull request. A esteira valida tudo e exporta o ARM com o pacote oficial da Microsoft, e o deploy para o factory de produção usa workload identity federation, sem segredo. Mesmo template para dev e prd, só os parâmetros mudam.

**Link:** https://github.com/gorc-supply/dio-azure-databricks-04-adf-devops

**Imagem sugerida:** `images/14-pipeline-ci-cd.png`

---

## Bullets de currículo (a série inteira)

**Português**

- Construí quatro projetos de dados no Azure (Data Factory, ADLS Gen2, Databricks, Azure DevOps) com infraestrutura como código (ARM/Bicep), tags de custo, orçamentos e limpeza no mesmo dia, numa assinatura de avaliação.
- Implementei ingestão on-premises → Data Lake (raw/bronze) com Integration Runtime auto-hospedado e análises de MRP (cobertura, lead time, ABC) em notebooks Databricks versionados.
- Coloquei Data Factory e Databricks sob Git com pull requests obrigatórios e pipelines de CI/CD no Azure DevOps (validação, exportação de ARM, deploy por workload identity), sem tokens pessoais.

**English**

- Built four Azure data projects (Data Factory, ADLS Gen2, Databricks, Azure DevOps) with infrastructure as code (ARM/Bicep), cost tags, budgets and same-day teardown on a trial subscription.
- Implemented on-premises → data lake ingestion (raw/bronze) through a self-hosted Integration Runtime and MRP analytics (coverage, lead time, ABC) in version-controlled Databricks notebooks.
- Put Data Factory and Databricks under Git with mandatory pull requests and Azure DevOps CI/CD (validation, ARM export, workload identity deployment), with no personal access tokens.

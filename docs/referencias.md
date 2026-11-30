# Referências (Microsoft Learn, consultadas em 30/11/2026)

Nada do que está abaixo foi usado de memória: cada decisão do projeto que depende de comportamento do produto foi conferida nestas páginas.

## Integração Git do Data Factory

- [Source control in Azure Data Factory](https://learn.microsoft.com/azure/data-factory/source-control): as quatro formas de conectar (página inicial, canvas, hub Gerenciar, criação do factory), os campos do painel do Azure Repos (tenant, organização, projeto, repo, collaboration branch, publish branch, pasta raiz, "Import existing Data Factory resources to repository" e a branch de importação), a opção de **desabilitar o botão Publicar** ao editar a configuração, `publish_config.json`, Key Vault e segredos fora do Git, "Overwrite live mode" e desconectar/reconectar.
- [Microsoft.DataFactory/factories (template ARM)](https://learn.microsoft.com/azure/templates/microsoft.datafactory/factories): bloco `repoConfiguration` (`FactoryVSTSConfiguration`: `accountName`, `projectName`, `repositoryName`, `collaborationBranch`, `rootFolder`, `tenantId`, `disablePublish`, `lastCommitId`).
- [az datafactory configure-factory-repo](https://learn.microsoft.com/cli/azure/datafactory#az-datafactory-configure-factory-repo): plano B por CLI (extensão `datafactory`).

## CI/CD do Data Factory

- [Continuous integration and delivery in Azure Data Factory](https://learn.microsoft.com/azure/data-factory/continuous-integration-delivery): só o factory de desenvolvimento ligado ao Git; os outros ambientes recebem implantações.
- [Automated publishing for CI/CD](https://learn.microsoft.com/azure/data-factory/continuous-integration-delivery-improvements): pacote `@microsoft/azure-data-factory-utilities`, comandos `validate` e `export`, `package.json`, Node 20.x, o ARM exportado não publica no live, e o fluxo novo que dispensa o botão Publicar e o `adf_publish`.
- [Sample pre- and post-deployment script](https://learn.microsoft.com/azure/data-factory/continuous-integration-delivery-sample-script): parar os gatilhos antes da implantação e religar depois (`PrePostDeploymentScript.Ver2.ps1`, PowerShell Core + Az).
- [Use custom parameters with the Resource Manager template](https://learn.microsoft.com/azure/data-factory/continuous-integration-delivery-resource-manager-custom-parameters): `arm-template-parameters-definition.json` na pasta raiz, sintaxe `=`/`-`/`|`, aviso sobre `encryptedCredential`.

## Azure DevOps

- [Manually set an Azure Resource Manager workload identity service connection](https://learn.microsoft.com/azure/devops/pipelines/release/configure-workload-identity): service connection sem segredo, com managed identity ou app registration.
- [Use scripts to automate ARM workload identity service connections](https://learn.microsoft.com/azure/devops/pipelines/release/automate-service-connections): ordem identidade → service connection (`creationMode: Manual`) → credencial federada (issuer/subject devolvidos pelo Azure DevOps) → atribuição de papel.
- [Branch policies](https://learn.microsoft.com/azure/devops/repos/git/branch-policies): revisores mínimos, "Allow requestors to approve their own changes" e build validation com filtro de caminho.
- [Self-hosted Windows agents](https://learn.microsoft.com/azure/devops/pipelines/agents/windows-agent) e [paralelismo](https://learn.microsoft.com/azure/devops/pipelines/licensing/concurrent-jobs): por que o agente roda no meu PC.

## Preços

- [Preços do Data Factory](https://azure.microsoft.com/pricing/details/data-factory/data-pipeline/) e [API de preços de varejo](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices) (valores em `evidencias/precos-retail-api.txt`).

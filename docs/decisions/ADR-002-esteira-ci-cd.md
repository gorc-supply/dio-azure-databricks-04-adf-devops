# ADR-002 — Esteira de CI/CD do Data Factory

- **Data:** 30/11/2026
- **Status:** aceito

## Publicação automatizada, sem `adf_publish`

O CI usa o pacote npm `@microsoft/azure-data-factory-utilities` (versão fixa 1.0.3 em [build/package.json](../../build/package.json)) com Node 20, como pede o Learn. Dois comandos: `validate` (o "Validar tudo" do Studio) e `export` (o ARM que o botão Publicar gravava na `adf_publish`). O template sai como artefato `ArmTemplates`. O botão Publicar do Studio fica desabilitado.

Testei antes, localmente, contra os mesmos JSONs: o pacote baixa o bundle do ADF de `adf.azure.com` e roda tudo offline. O `factoryId` só dá nome ao factory no template, por isso o CI usa a assinatura zerada (`00000000-…`) e **não precisa de credencial nenhuma**. Isso também mantém o ID real da assinatura fora do YAML.

## Parâmetros de ambiente

O mesmo ARM serve para `dev` e `prd` trocando só o arquivo de parâmetros ([pipelines/parametros/prd.parameters.json](../../pipelines/parametros/prd.parameters.json)):

| Parâmetro do ARM | Origem |
|---|---|
| `factoryName` | sempre parametrizado pelo pacote |
| `ls_adls_lake_properties_typeProperties_url` | template padrão de parametrização (a `url` de todo linked service) |
| `pl_*_properties_parameters_pConteiner*_defaultValue` | **customização** em [adf/arm-template-parameters-definition.json](../../adf/arm-template-parameters-definition.json): o template padrão não parametriza pipelines, e eu quis que os contêineres também mudassem por ambiente |
| `tr_diario_0600_properties_0_parameters_*` | template padrão (parâmetros que o gatilho passa ao pipeline) |

O arquivo customizado foi montado a partir do template padrão publicado no Learn (copiado da página, não de memória) com um único acréscimo na seção de pipelines.

No laboratório, `dev` e `prd` apontam para o mesmo storage (a regra de custo é 1 storage). Numa empresa, o `prd.parameters.json` teria outra URL, e nada mais mudaria.

## Pré e pós-implantação sem PowerShell Core

O artefato exportado já traz o `PrePostDeploymentScript.ps1` da Microsoft. Ele exige PowerShell Core e os módulos Az, que não estão no meu PC (o agente). Instalar módulos no PC só para isso seria sujeira difícil de desfazer, então escrevi [pipelines/scripts/gatilhos-adf.ps1](../../pipelines/scripts/gatilhos-adf.ps1), que faz a parte de gatilhos com `az rest` dentro da tarefa `AzureCLI@2`:

- **pré:** para todo gatilho que estiver ligado no `prd` (gatilho ligado não aceita atualização);
- **pós:** liga só o que o template marca como `Started`.

O `tr_diario_0600` está `Stopped` no Git, então a pós-implantação o deixa parado, de propósito: o laboratório tem teto de 8 execuções e um gatilho diário ligado gastaria isso sozinho. A diferença em relação ao script oficial é que o meu não apaga recursos que saíram do template; o modo `Incremental` do ARM só cria e atualiza. Para um factory real eu usaria o script oficial num agente com PowerShell Core.

## Service connection com workload identity federation

- Identidade: **managed identity atribuída pelo usuário** `id-dio-dbx-cicd-brs-004`, criada pelo Bicep **dentro do grupo de recursos**. Escolhi managed identity em vez de app registration porque ela morre com o grupo: a limpeza apaga identidade, credencial federada e atribuição de papel de uma vez, e não sobra nada no Entra.
- Papel: **Data Factory Contributor só no grupo** `rg-dio-dbx-dev-brs-004` (inclui `Microsoft.Resources/deployments/*`, suficiente para implantar ARM e parar/ligar gatilhos). Nada de Contributor na assinatura.
- Criação na ordem do Learn: identidade → service connection `creationMode: Manual` (o Azure DevOps devolve emissor e subject) → credencial federada na identidade → autorização do pipeline. Tudo por REST/CLI ([tools/azdo.py](../../tools/azdo.py) `sc`). Nenhum segredo existe em lugar nenhum.

## Gatilhos do pipeline

- CI em PR (pela política da `main`) e em merge na `main`, só quando muda `adf/`, `pipelines/` ou `build/`.
- CD só na `main`, depois do CI, com o parâmetro `implantarPrd` (padrão `true`).

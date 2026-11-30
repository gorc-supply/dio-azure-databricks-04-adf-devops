# Integração Git do Data Factory: "após" e "durante" a criação

Fonte: [Source control in Azure Data Factory](https://learn.microsoft.com/azure/data-factory/source-control) e o template ARM de [Microsoft.DataFactory/factories](https://learn.microsoft.com/azure/templates/microsoft.datafactory/factories). Ver também [referencias.md](referencias.md).

## Os dois caminhos

| | "Após a criação" (demonstrado) | "Durante a criação" (documentado) |
|---|---|---|
| Onde | ADF Studio → **Gerenciar → Configuração do Git** (ou "Configurar repositório de código" na página inicial) | aba **Configuração do Git** do assistente de criação no portal, ou bloco `repoConfiguration` no ARM/Bicep |
| Quando usar | factory que já existe e tem pipelines publicados (o caso "legado"): a opção **importar recursos existentes** leva o que está no live para o repositório | factory novo, sem nada publicado ainda: ele já nasce versionado e ninguém edita no modo live |
| O que muda | o Studio passa a mostrar a branch, o botão Salvar commita e o modo live deixa de ser editável | o mesmo, mas desde o primeiro minuto |
| Risco | esquecer de importar e o repositório começar vazio enquanto o live tem tudo | nenhum específico; no portal, projeto e repo são digitados à mão (sem lista) |

### Como fiz o "após"

1. O Bicep criou o `adf-dio-dbx-dev-brs-004` **sem** `repoConfiguration`.
2. [scripts/04_adf_live.sh](../scripts/04_adf_live.sh) implantou linked service, datasets, pipelines e o gatilho direto no live, pela API do ARM: um factory "legado".
3. No Studio, Gerenciar → Configuração do Git → Configurar: Azure DevOps Git, tenant do Diretório Padrão, organização `gorc-supply`, projeto `dio-data-factory`, repositório `adf-almoxarifado`, collaboration branch `main`, branch de publicação `adf_publish` (padrão, nunca gerada), pasta raiz `/adf`, **Importar recursos existentes para o repositório**, importando para uma branch nova (`import/factory-legado`), porque a `main` só aceita PR.
4. PR da branch de importação para a `main`, com o CI do ADF validando, aprovação e merge.
5. Em Gerenciar → Configuração do Git → Editar, marquei **desabilitar o botão Publicar** (a publicação passa a ser da esteira).

### Como seria o "durante"

No Bicep ([infra/bicep/main.bicep](../infra/bicep/main.bicep)) o bloco existe e fica atrás do parâmetro `gitDuranteCriacao` (padrão `false`):

```bicep
var repoConfiguration = {
  type: 'FactoryVSTSConfiguration'
  accountName: gitOrganizacao      // gorc-supply
  projectName: gitProjeto          // dio-data-factory
  repositoryName: gitRepositorio   // adf-almoxarifado
  collaborationBranch: 'main'
  rootFolder: '/adf'
  tenantId: gitTenantId            // lido do az em tempo de execução, nunca gravado no repo
  disablePublish: true
}
...
properties: union({ publicNetworkAccess: 'Enabled' }, gitDuranteCriacao ? { repoConfiguration: repoConfiguration } : {})
```

O `prd` não tem esse bloco em hipótese nenhuma. No portal, a mesma configuração fica na aba **Git configuration** do assistente de criação (projeto e repositório digitados à mão). O print dessa aba (`08-assistente-criacao-git.png`) ficou pendente: o portal não carregou o conteúdo nos navegadores de automação no dia ([PENDENCIAS.md](../PENDENCIAS.md)).

## Boas práticas que segui (e por quê)

- **Só o factory de desenvolvimento ligado ao Git.** `test` e `prd` recebem apenas implantações da esteira. Se o `prd` tivesse Git, alguém poderia editar e salvar nele, e o ambiente deixaria de ser reprodutível a partir da `main`.
- **Pasta raiz dedicada (`/adf`).** O repositório também guarda YAML, Bicep, scripts e documentação. Com a raiz em `/adf`, o Studio só enxerga os artefatos do factory e o CI sabe exatamente o que validar. O `arm-template-parameters-definition.json` mora nessa pasta raiz, como o Learn exige.
- **Nunca editar no modo live com Git ligado.** O Studio já esconde o live para edição, mas a API e o PowerShell continuam publicando direto no serviço sem passar pelo Git. Mudança feita assim some no próximo deploy ou fica fora do histórico. No laboratório, a única escrita direta no live foi a do factory legado, antes da integração.
- **Segredos não vão para o Git.** O Data Factory não grava segredo no repositório: linked service com senha é publicado direto no serviço, fora do Git. O caminho certo é Key Vault ou identidade gerenciada. Aqui o `ls_adls_lake` usa a identidade gerenciada do próprio factory, então não existe segredo nenhum, e o mesmo JSON funciona no `prd` (que tem a própria identidade, com o mesmo papel no storage). O Learn alerta que `encryptedCredential` não é portável entre factories.
- **Conflitos e o botão "Atualizar".** Duas pessoas na mesma branch: o Studio carrega a branch quando abre, e quem salva por último sobre uma versão antiga recebe erro de conflito. O "Atualizar" do Studio recarrega a branch do Git. Na prática, uma branch de feature por pessoa e PR para juntar.
- **Desconectar e reconectar.** Desconectar (Gerenciar → Configuração do Git → Desconectar) não apaga nada do repositório nem do factory: o live continua com o que foi publicado. Reconectar com "importar recursos existentes" leva o live de volta para uma branch. É também a correção oficial quando a branch de publicação fica dessincronizada (a outra é "Substituir o modo live", que faz o caminho contrário: Git → live).
- **Publicar desabilitado.** Com a esteira publicando, um clique em Publicar no Studio sobrescreveria o `dev` com o que estiver na `main` naquele momento e criaria uma `adf_publish` que ninguém usa.

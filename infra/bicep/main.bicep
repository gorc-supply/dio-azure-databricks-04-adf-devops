// Desafio 4: storage ADLS Gen2, Data Factory dev (Git) e prd (destino do CD), identidade da service connection,
// RBAC e budget do grupo. Escopo: grupo de recursos (criado antes por scripts/02_infra.sh, com tags).
//
// Integração Git "durante a criação": o parâmetro gitDuranteCriacao liga o bloco repoConfiguration no factory dev.
// Neste projeto ele fica DESLIGADO de propósito, porque o desafio demonstra a integração "após a criação" (o dev
// nasce sem Git, como um factory legado, e é ligado pelo ADF Studio com importação). O prd nunca tem Git.

@description('Região de todos os recursos.')
param location string = resourceGroup().location

@description('Sufixo da convenção <tipo>-<projeto>-<ambiente>-<região>-<sequencial> sem o ambiente: dio-dbx / brs-004.')
param projeto string = 'dio-dbx'
param regiaoSeq string = 'brs-004'

@description('Storage ADLS Gen2 (sem hífen, único global).')
param storageName string = 'stdiodbxdevbrs004'

@description('Tags obrigatórias da série. O campo ambiente é sobrescrito por recurso (dev/prd).')
param tags object

@description('Object ID do usuário que sobe os arquivos do raw (Storage Blob Data Contributor). Vem do az, nunca do repo.')
param uploaderObjectId string

@description('Liga a integração Git no factory dev já na criação (repoConfiguration). Padrão: desligado.')
param gitDuranteCriacao bool = false

@description('Dados do Azure Repos para o repoConfiguration (só usados se gitDuranteCriacao = true).')
param gitOrganizacao string = 'gorc-supply'
param gitProjeto string = 'dio-data-factory'
param gitRepositorio string = 'adf-almoxarifado'
param gitTenantId string = ''

param budgetAmount int = 15
param budgetStartDate string
@secure()
param alertEmail string

var adfDevName = 'adf-${projeto}-dev-${regiaoSeq}'
var adfPrdName = 'adf-${projeto}-prd-${regiaoSeq}'
var identidadeCicdName = 'id-${projeto}-cicd-${regiaoSeq}'
var budgetName = 'budget-${projeto}-dev-${regiaoSeq}'

// IDs de papéis internos do Azure (públicos, iguais em todos os tenants)
var storageBlobDataContributor = 'ba92f5b4-2d11-453d-a403-e96b0029c9fe'
var dataFactoryContributor = '673868aa-7521-48a0-acc6-0f60742d39f5'

var repoConfiguration = {
  type: 'FactoryVSTSConfiguration'
  accountName: gitOrganizacao
  projectName: gitProjeto
  repositoryName: gitRepositorio
  collaborationBranch: 'main'
  rootFolder: '/adf'
  tenantId: gitTenantId
  disablePublish: true
}

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: storageName
  location: location
  tags: union(tags, { ambiente: 'dev' })
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: {
    accessTier: 'Hot'
    isHnsEnabled: true
    allowSharedKeyAccess: false
    allowBlobPublicAccess: false
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
  }
}

resource blob 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: storage
  name: 'default'
}

resource conteineres 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = [for c in [ 'raw', 'bronze' ]: {
  parent: blob
  name: c
  properties: { publicAccess: 'None' }
}]

resource adfDev 'Microsoft.DataFactory/factories@2018-06-01' = {
  name: adfDevName
  location: location
  tags: union(tags, { ambiente: 'dev', git: 'azure-repos' })
  identity: { type: 'SystemAssigned' }
  properties: union({ publicNetworkAccess: 'Enabled' }, gitDuranteCriacao ? { repoConfiguration: repoConfiguration } : {})
}

resource adfPrd 'Microsoft.DataFactory/factories@2018-06-01' = {
  name: adfPrdName
  location: location
  tags: union(tags, { ambiente: 'prd', git: 'nao-somente-cd' })
  identity: { type: 'SystemAssigned' }
  properties: { publicNetworkAccess: 'Enabled' }
}

// Identidade da service connection (workload identity federation, sem segredo). Mora no grupo: apagar o grupo
// apaga a identidade, a credencial federada e a atribuição de papel.
resource identidadeCicd 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identidadeCicdName
  location: location
  tags: union(tags, { ambiente: 'cicd' })
}

resource rbacAdfDev 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(storage.id, adfDev.id, storageBlobDataContributor)
  scope: storage
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', storageBlobDataContributor)
    principalId: adfDev.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource rbacAdfPrd 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(storage.id, adfPrd.id, storageBlobDataContributor)
  scope: storage
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', storageBlobDataContributor)
    principalId: adfPrd.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource rbacUploader 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(storage.id, uploaderObjectId, storageBlobDataContributor)
  scope: storage
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', storageBlobDataContributor)
    principalId: uploaderObjectId
    principalType: 'User'
  }
}

// Menor privilégio: o CD só precisa implantar ARM e parar/religar gatilhos dentro deste grupo.
resource rbacCicd 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(resourceGroup().id, identidadeCicd.id, dataFactoryContributor)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', dataFactoryContributor)
    principalId: identidadeCicd.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource budget 'Microsoft.Consumption/budgets@2024-08-01' = {
  name: budgetName
  properties: {
    category: 'Cost'
    amount: budgetAmount
    timeGrain: 'Monthly'
    timePeriod: { startDate: budgetStartDate }
    notifications: {
      'real-50': { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 50, thresholdType: 'Actual', contactEmails: [ alertEmail ] }
      'real-80': { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 80, thresholdType: 'Actual', contactEmails: [ alertEmail ] }
      'real-100': { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 100, thresholdType: 'Actual', contactEmails: [ alertEmail ] }
    }
  }
}

output adfDev string = adfDev.name
output adfPrd string = adfPrd.name
output storage string = storage.name
output identidadeCicd string = identidadeCicd.name
output budget string = budget.name
output gitNaCriacao bool = gitDuranteCriacao

<#
.SYNOPSIS
  Pré e pós-implantação do CD do Data Factory: para os gatilhos antes do ARM e religa depois.

.DESCRIPTION
  Equivale à parte de gatilhos do PrePostDeploymentScript.ps1 que o pacote @microsoft/azure-data-factory-utilities
  coloca no artefato (Learn: "Sample pre- and post-deployment script"). Aquele script usa PowerShell Core e os módulos
  Az, que não estão no agente self-hosted (meu PC). Este usa só o Azure CLI (az rest na API do ARM), já autenticado
  pela tarefa AzureCLI@2 com a service connection de workload identity federation. Ver ADR-002.

  -Fase pre : para todo gatilho que estiver Started no factory de destino (um gatilho ligado não aceita update).
  -Fase pos : liga só os gatilhos que o template traz com runtimeState = Started. O tr_diario_0600 está Stopped no
              Git, então continua parado de propósito (o laboratório tem teto de 8 execuções).

  Não apaga recursos que sumiram do template (o script da Microsoft faz isso com -deleteDeployment); aqui o
  modo Incremental do ARM só cria e atualiza.
#>
param(
  [Parameter(Mandatory = $true)][ValidateSet('pre', 'pos')][string]$Fase,
  [Parameter(Mandatory = $true)][string]$ResourceGroup,
  [Parameter(Mandatory = $true)][string]$Factory,
  [Parameter(Mandatory = $true)][string]$ArmTemplate
)
$ErrorActionPreference = 'Stop'
$sub = az account show --query id -o tsv
$base = "https://management.azure.com/subscriptions/$sub/resourceGroups/$ResourceGroup/providers/Microsoft.DataFactory/factories/$Factory"
$api = 'api-version=2018-06-01'

function Invoke-Az([string]$metodo, [string]$url) {
  $saida = az rest --method $metodo --url $url
  if ($LASTEXITCODE -ne 0) { throw "az rest $metodo falhou" }
  if ($saida) { return ($saida | Out-String | ConvertFrom-Json) }
}

$implantados = @((Invoke-Az get "$base/triggers?$api").value)
Write-Host "Gatilhos hoje no ${Factory}: $($implantados.Count)"

if ($Fase -eq 'pre') {
  $ligados = @($implantados | Where-Object { $_.properties.runtimeState -eq 'Started' })
  if ($ligados.Count -eq 0) { Write-Host "Nenhum gatilho ligado: nada a parar." }
  foreach ($t in $ligados) {
    Invoke-Az post "$base/triggers/$($t.name)/stop?$api" | Out-Null
    Write-Host "Parado: $($t.name)"
  }
}
else {
  $tpl = Get-Content $ArmTemplate -Raw -Encoding UTF8 | ConvertFrom-Json
  $noTemplate = @($tpl.resources | Where-Object { $_.type -eq 'Microsoft.DataFactory/factories/triggers' })
  foreach ($r in $noTemplate) {
    $nome = [regex]::Match($r.name, "'/([^']+)'").Groups[1].Value   # [concat(parameters('factoryName'), '/tr_x')]
    if ($r.properties.runtimeState -eq 'Started') {
      Invoke-Az post "$base/triggers/$nome/start?$api" | Out-Null
      Write-Host "Ligado: $nome"
    }
    else {
      Write-Host "$nome fica parado (runtimeState = $($r.properties.runtimeState) no template)"
    }
  }
}

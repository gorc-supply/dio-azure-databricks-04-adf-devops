<#
.SYNOPSIS
  Instala e registra o agente self-hosted do Azure Pipelines neste PC (pool Default), fora do repositório.

.DESCRIPTION
  Organizações novas do Azure DevOps não têm paralelismo hospedado gratuito sem pedido de liberação (ADR-003).
  O self-hosted gratuito (1 job) é automático, então o agente roda aqui, em modo INTERATIVO, só durante a sessão.

  Autenticação do registro: o config.cmd aceita um token OAuth 2.0 no lugar do PAT (Learn, "Self-hosted Windows
  agents", --auth pat --token). Uso um token Microsoft Entra de curta duração do `az account get-access-token`,
  passado pela variável VSTS_AGENT_INPUT_TOKEN (nunca na linha de comando, nunca impresso, apagada em seguida).
  Se o token Entra for recusado, o script pede um PAT num prompt oculto (Read-Host -AsSecureString).

  Depois de registrado, o agente usa a própria credencial (chave gerada no registro); o token não é guardado.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\agente\instalar-agente.ps1 -OrgUrl https://dev.azure.com/<org>
  powershell -ExecutionPolicy Bypass -File scripts\agente\instalar-agente.ps1 -OrgUrl https://dev.azure.com/<org> -Remover
#>
param(
  [Parameter(Mandatory = $true)][string]$OrgUrl,
  [string]$Pool = "Default",
  [string]$AgentName = "agente-pc-dio",
  [string]$Dir = (Join-Path $env:LOCALAPPDATA "dio-azp-agent"),
  [switch]$Remover,
  [switch]$ComPython   # copia o Python 3.12 para o cache de ferramentas (só o Desafio 3 precisava)
)
$ErrorActionPreference = "Stop"
$AzDevOpsResource = "499b84ac-1321-427f-aa17-267ca6975798"  # ID público do Azure DevOps no Entra

function Set-AgentToken {
  $tok = az account get-access-token --resource $AzDevOpsResource --query accessToken -o tsv 2>$null
  if (-not $tok) {
    $sec = Read-Host -AsSecureString "Cole o PAT do Azure DevOps (escopo Agent Pools: Read & manage). Não aparece na tela"
    $tok = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
  }
  $env:VSTS_AGENT_INPUT_TOKEN = $tok
}

if ($Remover) {
  if (Test-Path "$Dir\config.cmd") {
    Set-AgentToken
    try { & "$Dir\config.cmd" remove --unattended --auth pat } finally { Remove-Item Env:\VSTS_AGENT_INPUT_TOKEN -ErrorAction SilentlyContinue }
  }
  Remove-Item -Recurse -Force $Dir -ErrorAction SilentlyContinue
  Write-Host "Agente removido do pool e pasta $Dir apagada."
  exit 0
}

if (-not (Test-Path "$Dir\config.cmd")) {
  New-Item -ItemType Directory -Force $Dir | Out-Null
  $rel = Invoke-RestMethod "https://api.github.com/repos/microsoft/azure-pipelines-agent/releases/latest" -UseBasicParsing
  $ver = $rel.tag_name.TrimStart("v")
  $zip = Join-Path $env:TEMP "vsts-agent-win-x64-$ver.zip"
  Write-Host "Baixando o agente $ver"
  Invoke-WebRequest "https://download.agent.dev.azure.com/agent/$ver/vsts-agent-win-x64-$ver.zip" -OutFile $zip -UseBasicParsing
  Expand-Archive $zip -DestinationPath $Dir -Force
  Remove-Item $zip
}

# Python 3.12 no cache de ferramentas do agente (só com -ComPython): o UsePythonVersion@0 do YAML do Desafio 3
# funcionava igual ao hospedado. A esteira do Desafio 4 usa Node (UseNode@1 baixa sozinho), não Python.
if ($ComPython) {
  $py = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312"
  $pyVer = (& "$py\python.exe" -c "import platform; print(platform.python_version())").Trim()
  $toolPy = Join-Path $Dir "_work\_tool\Python\$pyVer"
  if (-not (Test-Path "$toolPy\x64.complete")) {
    New-Item -ItemType Directory -Force "$toolPy\x64" | Out-Null
    Copy-Item "$py\*" "$toolPy\x64" -Recurse -Force
    New-Item -ItemType File -Force "$toolPy\x64.complete" | Out-Null
    Write-Host "Python $pyVer copiado para o cache de ferramentas do agente"
  }
}

Set-AgentToken
try {
  & "$Dir\config.cmd" --unattended --url $OrgUrl --auth pat --pool $Pool --agent $AgentName --replace --work "_work"
  if ($LASTEXITCODE -ne 0) { throw "config.cmd falhou ($LASTEXITCODE)" }
} finally {
  Remove-Item Env:\VSTS_AGENT_INPUT_TOKEN -ErrorAction SilentlyContinue
}
Write-Host "Agente '$AgentName' registrado no pool '$Pool'. Para rodar (modo interativo): & '$Dir\run.cmd'"

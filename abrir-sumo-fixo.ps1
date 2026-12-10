# Mesmo cenário desbalanceado, com plano fixo, para contrastar com o atuado.
# Argumentos extras também valem. Exemplos:
#   .\abrir-sumo-fixo.ps1
#   .\abrir-sumo-fixo.ps1 -Cenario madrugada
#   .\abrir-sumo-fixo.ps1 -Duracao 600

param(
    [string]$Cenario = "desbalanceado",
    [string]$Controle = "fixo",
    [string]$Duracao,
    [int]$Atraso,
    [string]$DemandaVisao,
    [int]$Semente
)

$params = @{
    Cenario  = $Cenario
    Controle = $Controle
}
if ($PSBoundParameters.ContainsKey("Duracao")) { $params["Duracao"] = $Duracao }
if ($PSBoundParameters.ContainsKey("Atraso")) { $params["Atraso"] = $Atraso }
if ($PSBoundParameters.ContainsKey("DemandaVisao")) { $params["DemandaVisao"] = $DemandaVisao }
if ($PSBoundParameters.ContainsKey("Semente")) { $params["Semente"] = $Semente }

& (Join-Path $PSScriptRoot "abrir-sumo.ps1") @params
if ($null -ne $LASTEXITCODE) {
    foreach ($arg in [Environment]::GetCommandLineArgs()) {
        if ($arg -eq "-File" -or $arg -eq "-file") { exit $LASTEXITCODE }
    }
}

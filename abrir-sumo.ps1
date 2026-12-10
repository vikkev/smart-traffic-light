# Abre o sumo-gui para a apresentação do TCC.
# Padrão: cenário desbalanceado, controle atuado (maior contraste com o fixo).
# Entra na pasta deste script, usa ou cria o .venv e instala requirements.txt
# com "python -m pip" quando precisa (evita pip.exe, que o AppLocker às vezes bloqueia).
#
# Exemplos:
#   .\abrir-sumo.ps1
#   .\abrir-sumo.ps1 -Cenario pico
#   .\abrir-sumo.ps1 -Cenario medio -Controle fixo -Duracao 600
#   .\abrir-sumo-fixo.ps1
#
# Dois cliques: prefira abrir-sumo.bat se a política de execução bloquear este arquivo.

param(
    [string]$Cenario = "desbalanceado",
    [string]$Controle = "atuado",
    [string]$Duracao,
    [int]$Atraso,
    [string]$DemandaVisao,
    [int]$Semente
)

$ErrorActionPreference = "Continue"
if (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}

$script:Python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
# Dentro de Main o $PSBoundParameters é o da função, não o do script.
$script:PassouDuracao = $PSBoundParameters.ContainsKey("Duracao")
$script:PassouAtraso = $PSBoundParameters.ContainsKey("Atraso")
$script:PassouDemanda = $PSBoundParameters.ContainsKey("DemandaVisao")
$script:PassouSemente = $PSBoundParameters.ContainsKey("Semente")

function Esperar-Tecla {
    Write-Host ""
    Write-Host "Pressione qualquer tecla para fechar."
    try {
        $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
    } catch {
        try { Read-Host | Out-Null } catch { }
    }
}

function Sair-ComCodigo([int]$Codigo) {
    $global:LASTEXITCODE = $Codigo
    foreach ($arg in [Environment]::GetCommandLineArgs()) {
        if ($arg -eq "-File" -or $arg -eq "-file") { exit $Codigo }
    }
}

function Falhar([string]$Mensagem) {
    Write-Host ""
    Write-Host $Mensagem
    Esperar-Tecla
    Sair-ComCodigo 1
}

function New-AmbienteVirtual {
    $script:VenvCriado = $false
    $candidatos = @(
        @{ Exe = "py"; Args = @("-3", "-m", "venv", ".venv") },
        @{ Exe = "python"; Args = @("-m", "venv", ".venv") },
        @{ Exe = "python3"; Args = @("-m", "venv", ".venv") }
    )
    foreach ($c in $candidatos) {
        if (-not (Get-Command $c.Exe -ErrorAction SilentlyContinue)) { continue }
        & $c.Exe @($c.Args)
        if (Test-Path -LiteralPath $script:Python) {
            $script:VenvCriado = $true
            return
        }
    }
}

function Gravar-Carimbo {
    try {
        $carimbo = Join-Path $PSScriptRoot ".venv\.requirements-instalados"
        Set-Content -LiteralPath $carimbo -Value "ok" -Encoding ascii
    } catch { }
}

function Instalar-Dependencias {
    $script:Instalou = $false
    $req = Join-Path $PSScriptRoot "requirements.txt"
    Write-Host ""
    Write-Host "Instalando dependências com python -m pip ..."
    Write-Host "Na primeira vez isso pode demorar."
    & $script:Python -m pip install --disable-pip-version-check -r $req
    $codigo = $LASTEXITCODE
    if ($codigo -ne 0) {
        Write-Host "Tentando de novo com python -m ensurepip ..."
        & $script:Python -m ensurepip --upgrade
        $codigo = $LASTEXITCODE
        if ($codigo -ne 0) { return }
        & $script:Python -m pip install --disable-pip-version-check -r $req
        $codigo = $LASTEXITCODE
        if ($codigo -ne 0) { return }
    }
    Gravar-Carimbo
    $script:Instalou = $true
}

# 0 carimbo atual, 1 requirements.txt mais novo, 2 ainda sem carimbo.
function Get-EstadoCarimbo {
    $codigo = @'
import sys
from pathlib import Path
r = Path("requirements.txt")
s = Path(".venv") / ".requirements-instalados"
if s.is_file() and s.stat().st_mtime >= r.stat().st_mtime:
    sys.exit(0)
sys.exit(2 if not s.is_file() else 1)
'@
    & $script:Python -c $codigo 1>$null 2>$null
    if ($null -eq $LASTEXITCODE) { return 1 }
    return [int]$LASTEXITCODE
}

function Main {
    try {
        $Host.UI.RawUI.WindowTitle = "Semaforo SUMO"
    } catch { }

    Set-Location -LiteralPath $PSScriptRoot
    if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot "requirements.txt"))) {
        Falhar "Não achei requirements.txt ao lado deste script."
        return
    }

    if (-not (Test-Path -LiteralPath $script:Python)) {
        Write-Host "Criando o ambiente virtual .venv ..."
        New-AmbienteVirtual
        if (-not $script:VenvCriado) {
            Falhar "Não consegui criar o .venv. Instale o Python 3.10 ou mais novo e tente de novo."
            return
        }
    }

    & $script:Python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
    if ($LASTEXITCODE -ne 0) {
        Falhar "O .venv precisa de Python 3.10 ou mais novo."
        return
    }

    $acao = "nada"
    & $script:Python -c "import sumo" 1>$null 2>$null
    if ($LASTEXITCODE -ne 0) { $acao = "instalar" }

    $estado = Get-EstadoCarimbo
    if ($acao -eq "nada" -and $estado -eq 1) { $acao = "instalar" }
    if ($acao -eq "nada" -and $estado -eq 2) { $acao = "carimbo" }

    if ($acao -eq "instalar") {
        Instalar-Dependencias
        if (-not $script:Instalou) {
            Falhar "A instalação falhou. Confira a conexão com a internet e o Python do .venv."
            return
        }
    } elseif ($acao -eq "carimbo") {
        Gravar-Carimbo
    }

    Write-Host "Ambiente pronto."
    Write-Host "Cenário $Cenario, controle $Controle."
    Write-Host "Abrindo o sumo-gui. Aguarde a janela."
    Write-Host ""

    $env:PATH = (Join-Path $PSScriptRoot ".venv\Scripts") + ";" + $env:PATH
    $demoArgs = @("-m", "simulacao.demo", "--cenario", $Cenario, "--controle", $Controle)
    if ($script:PassouDuracao) { $demoArgs += @("--duracao", [string]$Duracao) }
    if ($script:PassouAtraso) { $demoArgs += @("--atraso", [string]$Atraso) }
    if ($script:PassouDemanda) { $demoArgs += @("--demanda-visao", $DemandaVisao) }
    if ($script:PassouSemente) { $demoArgs += @("--semente", [string]$Semente) }

    & $script:Python @demoArgs
    $rc = $LASTEXITCODE
    if ($null -eq $rc) { $rc = 1 }

    Write-Host ""
    if ($rc -ne 0) {
        Write-Host "A simulação encerrou com erro $rc."
    } else {
        Write-Host "Simulação encerrada."
    }
    Esperar-Tecla
    Sair-ComCodigo $rc
}

Main

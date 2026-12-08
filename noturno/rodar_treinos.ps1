# Roda os treinos de um ou mais metodos, um protocolo depois do outro, sem precisar de ninguem no computador.
# - impede o Windows de dormir enquanto treina;
# - se o Python cair, tenta de novo com --retomar (ate 4 tentativas por protocolo);
# - pula protocolos que ja tem resultado.json (nunca sobrescreve um resultado pronto);
# - salva, junto dos resultados, o ambiente (versoes, commit, placa), o uso da placa minuto a minuto
#   e um resumo da execucao (inicio, fim, tentativas, codigos de saida);
# - no fim, suspende o computador (a menos que -SemSuspender).
#
# Uso:  powershell -ExecutionPolicy Bypass -File noturno\rodar_treinos.ps1 -Metodo flip_v -Protocolos 1,2
#       varios metodos em sequencia (suspende so no fim de todos):  -Metodo "lmfd_pad,ssan_r"
# Ensaio rapido (nao suspende, saida em resultados\ensaio_*):  ... -Ensaio
param(
    [string]$Metodo = "flip_v",    # um ou mais, separados por virgula
    [string]$Protocolos = "1,2",   # texto, porque -File nao converte "1,2" em lista
    [switch]$Ensaio,
    [switch]$SemSuspender,
    [string]$NomeTarefa = "",
    [string]$Projeto = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = "Continue"
$listaProtocolos = @($Protocolos -split "[,; ]+" | Where-Object { $_ } | ForEach-Object { [int]$_ })
foreach ($p in $listaProtocolos) { if ($p -notin 1, 2) { throw "Protocolo invalido: $p (use 1 e/ou 2)" } }
$listaMetodos = @($Metodo -split "[,; ]+" | Where-Object { $_ })
foreach ($m in $listaMetodos) {
    if (-not (Test-Path (Join-Path $Projeto "treino\$m.py"))) { throw "Metodo invalido: $m (nao existe treino\$m.py)" }
}
$nomeMetodos = $listaMetodos -join "+"
$py = Join-Path $Projeto ".venv\Scripts\python.exe"
$pastaNoturno = Split-Path -Parent $MyInvocation.MyCommand.Path
$carimbo = Get-Date -Format "yyyy-MM-dd_HHmm"
$logGeral = Join-Path $pastaNoturno "noturno_$($nomeMetodos)_$carimbo.log"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

function Escrever($texto) {
    $linha = "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $texto"
    Add-Content -Path $logGeral -Value $linha -Encoding UTF8
}

# Mantem o sistema acordado enquanto este processo existir (nao muda configuracao nenhuma do Windows).
Add-Type -Namespace Win32 -Name Energia -MemberDefinition @"
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);
"@
[void][Win32.Energia]::SetThreadExecutionState([uint32]"0x80000001")  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED

Set-Location $Projeto
Escrever "Inicio: metodos=$($listaMetodos -join ',') protocolos=$($listaProtocolos -join ',') ensaio=$Ensaio"
$resumo = @()

$pares = foreach ($m in $listaMetodos) { foreach ($p in $listaProtocolos) { [pscustomobject]@{ m = $m; p = $p } } }
foreach ($par in $pares) {
    $m = $par.m; $p = $par.p
    $nomeSaida = if ($Ensaio) { "ensaio_$($m)_p$p" } else { "$($m)_p$p" }
    $saida = Join-Path "resultados" $nomeSaida
    $saidaAbs = Join-Path $Projeto $saida
    New-Item -ItemType Directory -Force -Path $saidaAbs | Out-Null
    $resultado = Join-Path $saidaAbs "resultado.json"
    if (Test-Path $resultado) {
        Escrever "$m P$p ja tem resultado.json; pulando para nao sobrescrever."
        $resumo += [ordered]@{ metodo = $m; protocolo = $p; status = "ja_existia" }
        continue
    }

    # Ambiente usado (para o relatorio e para reproduzir)
    $amb = Join-Path $saidaAbs "ambiente.txt"
    "Data: $(Get-Date -Format o)" | Out-File $amb -Encoding UTF8
    "Commit: $(git rev-parse HEAD)" | Out-File $amb -Append -Encoding UTF8
    "Submodulos:" | Out-File $amb -Append -Encoding UTF8
    git submodule status 2>&1 | Out-File $amb -Append -Encoding UTF8
    "Alteracoes locais em relacao ao commit:" | Out-File $amb -Append -Encoding UTF8
    git -c core.safecrlf=false diff -- treino pipeline 2>$null | Out-File $amb -Append -Encoding UTF8
    "Python: $(& $py --version 2>&1)" | Out-File $amb -Append -Encoding UTF8
    & $py -c "import torch,torchvision,numpy,cv2;print('torch',torch.__version__,'cuda',torch.version.cuda,'cudnn',torch.backends.cudnn.version());print('torchvision',torchvision.__version__,'numpy',numpy.__version__,'opencv',cv2.__version__);print('placa',torch.cuda.get_device_name(0))" 2>&1 | Out-File $amb -Append -Encoding UTF8
    nvidia-smi 2>&1 | Out-File $amb -Append -Encoding UTF8
    "pip freeze:" | Out-File $amb -Append -Encoding UTF8
    & $py -m pip freeze 2>&1 | Out-File $amb -Append -Encoding UTF8

    # Uso da placa minuto a minuto (temperatura, uso, memoria, energia, clock)
    $gpuCsv = Join-Path $saidaAbs "uso_placa.csv"
    $consulta = "--query-gpu=timestamp,temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw,clocks.sm,clocks_event_reasons.active"
    nvidia-smi $consulta --format=csv 2>$null | Select-Object -First 1 | Out-File $gpuCsv -Encoding UTF8
    $monitor = Start-Job -ScriptBlock {
        param($arquivo, $consulta)
        while ($true) {
            nvidia-smi $consulta --format=csv,noheader 2>$null | Out-File $arquivo -Append -Encoding UTF8
            Start-Sleep -Seconds 60
        }
    } -ArgumentList $gpuCsv, $consulta

    $argsBase = "treino/$m.py --dados saidas --protocolo $p --listas oulu/Protocols/Protocol_$p --saida $saida"
    if ($Ensaio) { $argsBase += " --max-lotes 3 --epocas 2" }
    $console = Join-Path $saidaAbs "saida_console.log"
    $inicio = Get-Date
    $codigos = @()
    $tentativa = 0
    $ok = $false
    while (-not $ok -and $tentativa -lt 4) {
        $tentativa++
        $extra = ""
        if ($tentativa -gt 1 -or (Test-Path (Join-Path $saidaAbs "ultimo.pth"))) { $extra = " --retomar" }
        Escrever "$m P$p tentativa $tentativa : python $argsBase$extra"
        "`n===== tentativa $tentativa  $(Get-Date -Format o)  args: $argsBase$extra =====" | Out-File $console -Append -Encoding UTF8
        cmd /c "`"$py`" -X utf8 $argsBase$extra >> `"$console`" 2>&1"
        $codigo = $LASTEXITCODE
        $codigos += $codigo
        $ok = ($codigo -eq 0) -and (Test-Path $resultado)
        Escrever "$m P$p tentativa $tentativa terminou com codigo $codigo (resultado: $ok)"
        if (-not $ok) {
            if ((Get-Content $console -Tail 5 -ErrorAction SilentlyContinue) -match "Faltou mem") {
                Escrever "$m P${p}: faltou memoria na placa; nao adianta repetir com o mesmo lote."
                break
            }
            Start-Sleep -Seconds 60
        }
    }
    if ($monitor) { Stop-Job $monitor -ErrorAction SilentlyContinue; Remove-Job $monitor -Force -ErrorAction SilentlyContinue }
    $fim = Get-Date
    $item = [ordered]@{
        metodo = $m; protocolo = $p; status = $(if ($ok) { "ok" } else { "falhou" }); inicio = $inicio.ToString("o"); fim = $fim.ToString("o")
        duracao_horas = [math]::Round(($fim - $inicio).TotalHours, 3); tentativas = $tentativa; codigos_saida = $codigos
        comando = "python $argsBase"
    }
    $item | ConvertTo-Json | Out-File (Join-Path $saidaAbs "execucao.json") -Encoding UTF8
    $resumo += $item
    Escrever "$m P${p}: $($item.status) em $($item.duracao_horas) h"
}

$resumo | ConvertTo-Json -Depth 4 | Out-File (Join-Path $pastaNoturno "resumo_$($nomeMetodos)_$carimbo.json") -Encoding UTF8
Escrever "Fim de todos os protocolos."
[void][Win32.Energia]::SetThreadExecutionState([uint32]"0x80000000")  # libera o sistema para dormir

if ($NomeTarefa) {
    Unregister-ScheduledTask -TaskName $NomeTarefa -Confirm:$false -ErrorAction SilentlyContinue
    Escrever "Tarefa agendada '$NomeTarefa' removida."
}

if (-not $Ensaio -and -not $SemSuspender) {
    Escrever "Suspendendo o computador em 60 s."
    Start-Sleep -Seconds 60
    Add-Type -AssemblyName System.Windows.Forms
    [void][System.Windows.Forms.Application]::SetSuspendState([System.Windows.Forms.PowerState]::Suspend, $false, $false)
} else {
    Escrever "Sem suspender (ensaio ou -SemSuspender)."
}

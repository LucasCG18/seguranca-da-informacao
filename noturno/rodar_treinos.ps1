# Roda os treinos de um ou mais metodos, protocolo por protocolo, sem precisar de ninguem no computador.
# - impede o Windows de dormir enquanto treina;
# - se o Python cair, tenta de novo com --retomar (ate 4 tentativas por treino);
# - pula treinos que ja tem resultado.json (nunca sobrescreve um resultado pronto);
# - salva, junto dos resultados, o ambiente (versoes, commit, placa), o uso da placa minuto a minuto
#   e um resumo da execucao (inicio, fim, tentativas, codigos de saida);
# - com -Fusao: depois dos tres metodos de um protocolo (ou dobra), roda treino\fusao.py nele;
# - protocolo 3 = 6 dobras (3_1 ... 3_6); no fim roda treino\resumo_p3.py (media +- desvio);
# - no fim, suspende o computador, mas so se ninguem mexeu nele nos ultimos minutos (ou nunca, com -SemSuspender).
#
# A ordem e protocolo por protocolo: todos os metodos (e a fusao) de uma dobra antes de passar para a proxima.
#
# Uso:  powershell -ExecutionPolicy Bypass -File noturno\rodar_treinos.ps1 -Metodo flip_v -Protocolos 1,2
#       varios metodos:   -Metodo "flip_v,lmfd_pad,ssan_r"
#       protocolo 3:      -Protocolos 3   (todas as dobras)  ou  -Protocolos "3_1,3_2"
#       com a fusao:      -Fusao
# Ensaio rapido (nao suspende, saida em resultados\ensaio\):  ... -Ensaio
param(
    [string]$Metodo = "flip_v",    # um ou mais, separados por virgula
    [string]$Protocolos = "1,2",   # texto, porque -File nao converte "1,2" em lista
    [switch]$Fusao,
    [switch]$Ensaio,
    [switch]$SemSuspender,
    [int]$MinutosParado = 15,      # so suspende se nao houve teclado/mouse nesse tempo
    [string]$NomeTarefa = "",
    [string]$Projeto = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = "Continue"
$listaProtocolos = @()
foreach ($t in @($Protocolos -split "[,; ]+" | Where-Object { $_ })) {
    if ($t -eq "3") { $listaProtocolos += 1..6 | ForEach-Object { "3_$_" } }
    elseif ($t -match '^(1|2|3_[1-6])$') { $listaProtocolos += $t }
    else { throw "Protocolo invalido: $t (use 1, 2, 3 ou 3_1 ... 3_6)" }
}
$listaMetodos = @($Metodo -split "[,; ]+" | Where-Object { $_ })
foreach ($m in $listaMetodos) {
    if (-not (Test-Path (Join-Path $Projeto "treino\$m.py"))) { throw "Metodo invalido: $m (nao existe treino\$m.py)" }
}
$metodosDaFusao = @("lmfd_pad", "flip_v", "ssan_r")
$nomeMetodos = $listaMetodos -join "+"
$py = Join-Path $Projeto ".venv\Scripts\python.exe"
$pastaNoturno = Split-Path -Parent $MyInvocation.MyCommand.Path
$carimbo = Get-Date -Format "yyyy-MM-dd_HHmm"
$prefixoLog = if ($Ensaio) { "ensaio_" } else { "" }
$logGeral = Join-Path $pastaNoturno "$($prefixoLog)noturno_$($nomeMetodos)_$carimbo.log"
$raizResultados = if ($Ensaio) { "resultados\ensaio" } else { "resultados" }
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

function Escrever($texto) {
    $linha = "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $texto"
    Add-Content -Path $logGeral -Value $linha -Encoding UTF8
}

# Argumentos de dados de cada protocolo: o 3 usa as listas filtradas de saidas\protocolo_3_<k>\listas.
function ArgsDoProtocolo($tok) {
    if ($tok -match '^3_(\d)$') { return "--protocolo 3 --dobra $($Matches[1]) --listas saidas/protocolo_3_$($Matches[1])/listas" }
    return "--protocolo $tok --listas oulu/Protocols/Protocol_$tok"
}

function GravarAmbiente($arquivo) {
    "Data: $(Get-Date -Format o)" | Out-File $arquivo -Encoding UTF8
    "Commit: $(git rev-parse HEAD)  (branch $(git rev-parse --abbrev-ref HEAD))" | Out-File $arquivo -Append -Encoding UTF8
    "Submodulos:" | Out-File $arquivo -Append -Encoding UTF8
    git submodule status 2>&1 | Out-File $arquivo -Append -Encoding UTF8
    "Alteracoes locais em relacao ao commit:" | Out-File $arquivo -Append -Encoding UTF8
    git -c core.safecrlf=false diff -- treino pipeline 2>$null | Out-File $arquivo -Append -Encoding UTF8
    "Arquivos novos ainda fora do git:" | Out-File $arquivo -Append -Encoding UTF8
    git ls-files --others --exclude-standard -- treino pipeline 2>$null | Out-File $arquivo -Append -Encoding UTF8
    "Python: $(& $py --version 2>&1)" | Out-File $arquivo -Append -Encoding UTF8
    & $py -c "import torch,torchvision,numpy,cv2;print('torch',torch.__version__,'cuda',torch.version.cuda,'cudnn',torch.backends.cudnn.version());print('torchvision',torchvision.__version__,'numpy',numpy.__version__,'opencv',cv2.__version__);print('placa',torch.cuda.get_device_name(0))" 2>&1 | Out-File $arquivo -Append -Encoding UTF8
    nvidia-smi 2>&1 | Out-File $arquivo -Append -Encoding UTF8
    "pip freeze:" | Out-File $arquivo -Append -Encoding UTF8
    & $py -m pip freeze 2>&1 | Out-File $arquivo -Append -Encoding UTF8
}

# Mantem o sistema acordado enquanto este processo existir (nao muda configuracao nenhuma do Windows).
Add-Type -Namespace Win32 -Name Energia -MemberDefinition @"
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);
[StructLayout(LayoutKind.Sequential)] public struct ULTIMA { public uint cbSize; public uint dwTime; }
[DllImport("user32.dll")] public static extern bool GetLastInputInfo(ref ULTIMA plii);
"@
[void][Win32.Energia]::SetThreadExecutionState([uint32]"0x80000001")  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED

function MinutosSemUso {
    $u = New-Object Win32.Energia+ULTIMA
    $u.cbSize = 8
    if (-not [Win32.Energia]::GetLastInputInfo([ref]$u)) { return [double]::MaxValue }
    $agora = [uint32]([Environment]::TickCount -band 0xFFFFFFFF)
    return ([uint32](($agora - $u.dwTime) -band 0xFFFFFFFF)) / 60000.0
}

Set-Location $Projeto
New-Item -ItemType Directory -Force -Path (Join-Path $Projeto $raizResultados) | Out-Null
Escrever "Inicio: metodos=$($listaMetodos -join ',') protocolos=$($listaProtocolos -join ',') fusao=$Fusao ensaio=$Ensaio"
$resumo = @()

# A fusao so roda se o teste automatico dela passar (como pede treino\fusao.md).
$fusaoLiberada = $false
if ($Fusao) {
    $testeLog = Join-Path $Projeto "$raizResultados\teste_fusao_$carimbo.log"
    cmd /c "`"$py`" -X utf8 -m unittest discover -s treino/testes -p test_fusao.py > `"$testeLog`" 2>&1"
    $fusaoLiberada = ($LASTEXITCODE -eq 0)
    Escrever "Teste automatico da fusao: $(if ($fusaoLiberada) { 'passou' } else { "FALHOU (ver $testeLog); a fusao sera pulada" })"
}

foreach ($p in $listaProtocolos) {
    $argsDados = ArgsDoProtocolo $p
    foreach ($m in $listaMetodos) {
        $saida = Join-Path $raizResultados "$($m)_p$p"
        $saidaAbs = Join-Path $Projeto $saida
        New-Item -ItemType Directory -Force -Path $saidaAbs | Out-Null
        $resultado = Join-Path $saidaAbs "resultado.json"
        if (Test-Path $resultado) {
            Escrever "$m P$p ja tem resultado.json; pulando para nao sobrescrever."
            $resumo += [ordered]@{ etapa = "treino"; metodo = $m; protocolo = $p; status = "ja_existia" }
            continue
        }

        GravarAmbiente (Join-Path $saidaAbs "ambiente.txt")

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

        $argsBase = "treino/$m.py --dados saidas $argsDados --saida $saida"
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
            etapa = "treino"; metodo = $m; protocolo = $p; status = $(if ($ok) { "ok" } else { "falhou" })
            inicio = $inicio.ToString("o"); fim = $fim.ToString("o")
            duracao_horas = [math]::Round(($fim - $inicio).TotalHours, 3); tentativas = $tentativa; codigos_saida = $codigos
            comando = "python $argsBase"
        }
        $item | ConvertTo-Json | Out-File (Join-Path $saidaAbs "execucao.json") -Encoding UTF8
        $resumo += $item
        Escrever "$m P${p}: $($item.status) em $($item.duracao_horas) h"
    }

    # Fusao deste protocolo/dobra, se os tres metodos ja tem resultado.
    if ($fusaoLiberada) {
        $saidaF = Join-Path $raizResultados "fusao_p$p"
        $saidaFAbs = Join-Path $Projeto $saidaF
        $faltam = @($metodosDaFusao | Where-Object { -not (Test-Path (Join-Path $Projeto "$raizResultados\$($_)_p$p\resultado.json")) })
        if (Test-Path (Join-Path $saidaFAbs "resultado.json")) {
            Escrever "fusao P$p ja tem resultado.json; pulando."
            $resumo += [ordered]@{ etapa = "fusao"; protocolo = $p; status = "ja_existia" }
        } elseif ($faltam.Count -gt 0) {
            Escrever "fusao P${p}: pulada, faltam os resultados de $($faltam -join ', ')."
            $resumo += [ordered]@{ etapa = "fusao"; protocolo = $p; status = "pulada"; faltam = $faltam }
        } else {
            New-Item -ItemType Directory -Force -Path $saidaFAbs | Out-Null
            GravarAmbiente (Join-Path $saidaFAbs "ambiente.txt")
            $argsF = "treino/fusao.py --dados saidas $argsDados --resultados $raizResultados --saida $saidaF"
            $console = Join-Path $saidaFAbs "saida_console.log"
            $inicio = Get-Date
            $codigos = @()
            $ok = $false
            for ($tentativa = 1; $tentativa -le 2 -and -not $ok; $tentativa++) {
                Escrever "fusao P$p tentativa $tentativa : python $argsF"
                "`n===== tentativa $tentativa  $(Get-Date -Format o)  args: $argsF =====" | Out-File $console -Append -Encoding UTF8
                cmd /c "`"$py`" -X utf8 $argsF >> `"$console`" 2>&1"
                $codigos += $LASTEXITCODE
                $ok = ($LASTEXITCODE -eq 0) -and (Test-Path (Join-Path $saidaFAbs "resultado.json"))
                Escrever "fusao P$p tentativa $tentativa terminou com codigo $LASTEXITCODE (resultado: $ok)"
                if (-not $ok -and $tentativa -lt 2) { Start-Sleep -Seconds 60 }
            }
            $fim = Get-Date
            $item = [ordered]@{
                etapa = "fusao"; protocolo = $p; status = $(if ($ok) { "ok" } else { "falhou" })
                inicio = $inicio.ToString("o"); fim = $fim.ToString("o")
                duracao_horas = [math]::Round(($fim - $inicio).TotalHours, 3); codigos_saida = $codigos; comando = "python $argsF"
            }
            $item | ConvertTo-Json | Out-File (Join-Path $saidaFAbs "execucao.json") -Encoding UTF8
            $resumo += $item
            Escrever "fusao P${p}: $($item.status) em $($item.duracao_horas) h"
        }
    }
}

if ($listaProtocolos | Where-Object { $_ -like "3_*" }) {
    $saidaResumo = cmd /c "`"$py`" -X utf8 treino/resumo_p3.py --resultados $raizResultados 2>&1"
    Escrever "Resumo do protocolo 3 (codigo $LASTEXITCODE): $raizResultados\resumo_p3.txt"
}

$resumo | ConvertTo-Json -Depth 4 | Out-File (Join-Path $pastaNoturno "$($prefixoLog)resumo_$($nomeMetodos)_$carimbo.json") -Encoding UTF8
Escrever "Fim de todos os protocolos."
[void][Win32.Energia]::SetThreadExecutionState([uint32]"0x80000000")  # libera o sistema para dormir

if ($NomeTarefa) {
    Unregister-ScheduledTask -TaskName $NomeTarefa -Confirm:$false -ErrorAction SilentlyContinue
    Escrever "Tarefa agendada '$NomeTarefa' removida."
}

$parado = MinutosSemUso
if ($Ensaio -or $SemSuspender) {
    Escrever "Sem suspender (ensaio ou -SemSuspender). Minutos sem uso agora: $([math]::Round($parado, 1))."
} elseif ($parado -lt $MinutosParado) {
    Escrever "Nao vou suspender: o computador foi usado ha $([math]::Round($parado, 1)) min (limite $MinutosParado min)."
} else {
    Escrever "Ninguem mexeu no computador ha $([math]::Round($parado, 1)) min. Suspendendo em 60 s."
    Start-Sleep -Seconds 60
    Add-Type -AssemblyName System.Windows.Forms
    [void][System.Windows.Forms.Application]::SetSuspendState([System.Windows.Forms.PowerState]::Suspend, $false, $false)
}

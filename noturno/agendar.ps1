# Cria uma tarefa no Agendador do Windows que roda rodar_treinos.ps1 imediatamente, fora de qualquer terminal.
# A tarefa se apaga sozinha no fim. Uso:
#   powershell -ExecutionPolicy Bypass -File noturno\agendar.ps1 -Metodo "flip_v,lmfd_pad,ssan_r" -Protocolos "1,2,3" -Fusao
param(
    [string]$Metodo = "flip_v",
    [string]$Protocolos = "1,2",
    [switch]$Fusao,
    [switch]$Ensaio,
    [switch]$SemSuspender
)
$nome = "Treino $($Metodo -replace "[,; ]+", "+") P$($Protocolos -replace "[,; ]+", "-")" + $(if ($Fusao) { " + fusao" } else { "" }) + $(if ($Ensaio) { " (ensaio)" } else { "" })
$argumentos = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSScriptRoot\rodar_treinos.ps1`" " +
              "-Metodo `"$Metodo`" -Protocolos `"$Protocolos`" -NomeTarefa `"$nome`""
if ($Fusao) { $argumentos += " -Fusao" }
if ($Ensaio) { $argumentos += " -Ensaio" }
if ($SemSuspender) { $argumentos += " -SemSuspender" }
$acao = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $argumentos -WorkingDirectory (Split-Path -Parent $PSScriptRoot)
$conf = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -DontStopOnIdleEnd `
        -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -Priority 4
$quem = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $nome -Action $acao -Settings $conf -Principal $quem -Force | Out-Null
Start-ScheduledTask -TaskName $nome
"Tarefa '$nome' iniciada."

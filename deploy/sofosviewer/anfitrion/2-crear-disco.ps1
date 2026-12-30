# Crea un VHDX FIJO en D: y lo agrega EN CALIENTE a la maquina (encargo 63). Nunca apaga ni reinicia la VM.
# En PowerShell como administrador, en el ANFITRION. Probar primero con -WhatIf:
#   .\2-crear-disco.ps1 -VM <vm> -Ruta D:\<carpeta>\sofosviewer.vhdx -TamanoGB <n> -ReservaAnfitrionGB <n> [-MaximoIOPS <n>] [-WhatIf]
# Sin valores por defecto. Sin acentos a proposito (PowerShell 5.1 lee el archivo como ANSI).
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$VM,
    [string]$Ruta,
    [string]$TamanoGB,
    [string]$ReservaAnfitrionGB,
    [string]$MaximoIOPS
)
$uso = 'Uso: 2-crear-disco.ps1 -VM <vm> -Ruta D:\...\x.vhdx -TamanoGB <n> -ReservaAnfitrionGB <n> [-MaximoIOPS <n>] [-WhatIf]'
if (-not $VM -or -not $Ruta -or -not $TamanoGB -or -not $ReservaAnfitrionGB) { [Console]::Error.WriteLine($uso); exit 2 }
if ($TamanoGB -notmatch '^[1-9]\d{0,5}$' -or $ReservaAnfitrionGB -notmatch '^\d{1,6}$' -or ($MaximoIOPS -and $MaximoIOPS -notmatch '^[1-9]\d{0,8}$')) {
    [Console]::Error.WriteLine($uso); exit 2
}
$ErrorActionPreference = 'Stop'

function Deny([string]$Motivo) { [Console]::Error.WriteLine("NO SE CREA: $Motivo"); exit 1 }

$completa = [IO.Path]::GetFullPath($Ruta)
if ($Ruta -notmatch '^[Dd]:\\' -or $completa -notmatch '^[Dd]:\\') { Deny "la ruta debe estar en D:" }
if ([IO.Path]::GetExtension($completa) -ne '.vhdx') { Deny "la ruta debe terminar en .vhdx" }
if (Test-Path -LiteralPath $completa) { Deny "ya existe $completa" }
if (-not (Test-Path -LiteralPath (Split-Path -Parent $completa) -PathType Container)) { Deny "no existe la carpeta de $completa" }

try { $maquina = @(Get-VM -Name $VM) } catch { Deny "no existe la maquina $VM" }
if ($maquina.Count -ne 1) { Deny "no existe la maquina $VM (o el nombre coincide con varias)" }
$scsi = @(Get-VMScsiController -VMName $VM | Sort-Object ControllerNumber)
if ($scsi.Count -eq 0) { Deny "la maquina no tiene controladora SCSI" }
if (@(Get-VMSnapshot -VMName $VM).Count -gt 0) { Deny "la maquina tiene puntos de control" }
if ([string]$maquina[0].ReplicationState -ne 'Disabled') { Deny "la maquina tiene replica activa" }

$pedido = [int64]$TamanoGB * 1GB
$libre = [int64](Get-Volume -DriveLetter D).SizeRemaining
if ($libre - $pedido -lt [int64]$ReservaAnfitrionGB * 1GB) {
    Deny ("en D: quedan {0} GB; con {1} GB de disco no se respeta la reserva de {2} GB" -f [math]::Floor($libre / 1GB), $TamanoGB, $ReservaAnfitrionGB)
}

$numero = $null
foreach ($c in $scsi) {
    $usadas = @($c.Drives | ForEach-Object { $_.ControllerLocation })
    foreach ($i in 0..63) {
        if ($usadas -notcontains $i) { $numero = $c.ControllerNumber; $ubicacion = $i; break }
    }
    if ($null -ne $numero) { break }
}
if ($null -eq $numero) { Deny "no quedan ubicaciones SCSI libres" }

$plan = "VHDX fijo de $TamanoGB GB en $completa, en la maquina $VM, SCSI $numero ubicacion $ubicacion"
if ($WhatIfPreference) {
    Write-Output "WhatIf: se crearia un $plan. No se hizo nada."
    exit 0
}
Write-Output "Se va a crear un $plan."
$respuesta = Read-Host "Escriba exactamente CREAR $VM"
if ($respuesta -cne "CREAR $VM") { Deny "no confirmado" }

if ($PSCmdlet.ShouldProcess($VM, "crear y agregar $completa")) {
    New-VHD -Path $completa -SizeBytes $pedido -Fixed | Out-Null
    $agregar = @{
        VMName             = $VM
        ControllerType     = 'SCSI'
        ControllerNumber   = $numero
        ControllerLocation = $ubicacion
        Path               = $completa
    }
    if ($MaximoIOPS) { $agregar.MaximumIOPS = [int64]$MaximoIOPS }
    try { Add-VMHardDiskDrive @agregar }
    catch {
        [Console]::Error.WriteLine("No se pudo agregar el disco: $_")
        [Console]::Error.WriteLine("El archivo $completa quedo creado; no se borra solo. Revise y agreguelo o eliminelo usted.")
        exit 1
    }
    $bytes = (Get-VHD -Path $completa).Size
    Write-Output "Disco agregado. En el servidor use estos datos:"
    Write-Output "    --bytes $bytes --lun $ubicacion"
}

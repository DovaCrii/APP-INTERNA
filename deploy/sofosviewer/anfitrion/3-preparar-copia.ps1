# Prepara en el anfitrion Windows la copia nocturna de originales (encargo 66, T13): cuenta local sin privilegios,
# carpetas con permisos, clave SSH y tarea programada (queda DESACTIVADA hasta probarla). Una sola vez, en
# PowerShell como administrador. Probar primero con -WhatIf. No formatea nada.
#   .\3-preparar-copia.ps1 -Config <copia.config.json> [-WhatIf]
# Sin valores por defecto: todo sale del archivo de configuracion (ver copia.config.ejemplo.json).
# Sin acentos a proposito (PowerShell 5.1 lee el archivo como ANSI).
[CmdletBinding(SupportsShouldProcess = $true)]
param([string]$Config)
$uso = 'Uso: 3-preparar-copia.ps1 -Config <copia.config.json> [-WhatIf]'
if (-not $Config) { [Console]::Error.WriteLine($uso); exit 2 }
$ErrorActionPreference = 'Stop'

function Deny([string]$Motivo) { [Console]::Error.WriteLine("NO SE PREPARA: $Motivo"); exit 1 }

try { $c = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json } catch { [Console]::Error.WriteLine("no se pudo leer $Config"); exit 2 }
$servidor = [string]$c.servidor
$usuario = [string]$c.usuario_servidor
$carpeta = [string]$c.carpeta
$destino = [string]$c.destino
$cuenta = [string]$c.cuenta_local
$hora = [string]$c.hora
$malo = @()
if ($servidor -notmatch '^[A-Za-z0-9][A-Za-z0-9.-]*$') { $malo += 'servidor' }
if ($usuario -notmatch '^[a-z_][a-z0-9_-]*$') { $malo += 'usuario_servidor' }
if ($carpeta -notmatch '^[A-Za-z]:\\[A-Za-z0-9._\\-]*[A-Za-z0-9_-]$') { $malo += 'carpeta' }
if ($destino -notmatch '^[A-Za-z]:\\[^"*?<>|:]*[^"*?<>|:\\]$') { $malo += 'destino' }
if ($cuenta -notmatch '^[A-Za-z0-9_-]{1,20}$') { $malo += 'cuenta_local' }
if ($hora -notmatch '^([01]\d|2[0-3]):[0-5]\d$') { $malo += 'hora' }
if ($malo.Count) { [Console]::Error.WriteLine("config: ausente o no valido: $($malo -join ', ')"); exit 2 }

$marca = Join-Path $destino '.sofos-originales'
$copiador = Join-Path $PSScriptRoot '4-copiar-originales.ps1'
$descripcion = 'SOFOS copia de originales'
$tarea = 'SOFOS copia de originales'

if (-not (Test-Path -LiteralPath $copiador -PathType Leaf)) { Deny "falta $copiador" }
try { $volumen = Get-Volume -DriveLetter $destino.Substring(0, 1) } catch { Deny "no existe la unidad de $destino" }
if ('NTFS', 'ReFS' -notcontains [string]$volumen.FileSystem) {
    Deny "la unidad de $destino es $($volumen.FileSystem) y no admite permisos NTFS (no se formatea)"
}
# No se cambian permisos de una carpeta que ya tiene otras cosas
if ((Test-Path -LiteralPath $destino) -and -not (Test-Path -LiteralPath $marca) -and @(Get-ChildItem -LiteralPath $destino -Force).Count) {
    Deny "$destino ya tiene contenido y no tiene la marca de originales"
}
if ((Test-Path -LiteralPath $carpeta) -and -not (Test-Path -LiteralPath (Join-Path $carpeta '4-copiar-originales.ps1')) -and @(Get-ChildItem -LiteralPath $carpeta -Force).Count) {
    Deny "$carpeta ya tiene contenido ajeno"
}
# Una cuenta existente solo se reutiliza si la creo este guion y no es administradora
$existente = Get-LocalUser -Name $cuenta -ErrorAction SilentlyContinue
if ($existente) {
    if ([string]$existente.Description -cne $descripcion) { Deny "ya existe la cuenta $cuenta y no es la de copia" }
    $admins = @(Get-LocalGroupMember -SID 'S-1-5-32-544' | ForEach-Object { $_.Name })
    if ($admins -contains "$env:COMPUTERNAME\$cuenta") { Deny "la cuenta $cuenta es administradora" }
}

$plan = @(
    "cuenta local $cuenta, sin privilegios de administrador",
    "$carpeta : guion, configuracion y clave SSH (la cuenta solo lee)",
    "$destino : la cuenta escribe; marca .sofos-originales",
    "tarea '$tarea' todos los dias a las $hora, desactivada"
)
if ($WhatIfPreference) {
    Write-Output "WhatIf: se prepararia:"
    $plan | ForEach-Object { Write-Output "    $_" }
    Write-Output "No se hizo nada."
    exit 0
}
$yo = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $yo.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { Deny 'ejecutelo como administrador' }
if (-not $PSCmdlet.ShouldProcess($env:COMPUTERNAME, ($plan -join '; '))) { exit 0 }

function Set-Permisos([string]$Ruta, [string[]]$Permisos) {
    & icacls.exe $Ruta /inheritance:r /grant:r $Permisos | Out-Null
    if ($LASTEXITCODE -ne 0) { Deny "no se pudieron fijar los permisos de $Ruta" }
}

# Contrasena al azar: no se muestra ni se guarda fuera del programador de tareas
$bytes = New-Object byte[] 24
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$clave = 'Aa1!' + [Convert]::ToBase64String($bytes)
$secreta = ConvertTo-SecureString $clave -AsPlainText -Force
if ($existente) { Set-LocalUser -Name $cuenta -Password $secreta }
else {
    New-LocalUser -Name $cuenta -Password $secreta -Description $descripcion -PasswordNeverExpires -UserMayNotChangePassword | Out-Null
}
$identidad = "$env:COMPUTERNAME\$cuenta"
# SIDs: los nombres de SYSTEM y Administradores cambian con el idioma de Windows
$base = @('*S-1-5-18:(OI)(CI)F', '*S-1-5-32-544:(OI)(CI)F')

[void][IO.Directory]::CreateDirectory($carpeta)
Set-Permisos $carpeta ($base + "${identidad}:(OI)(CI)RX")
$guion = Join-Path $carpeta '4-copiar-originales.ps1'
$ajustes = Join-Path $carpeta 'copia.config.json'
Copy-Item -LiteralPath $copiador -Destination $guion -Force
if ((Resolve-Path -LiteralPath $Config).Path -ne $ajustes) { Copy-Item -LiteralPath $Config -Destination $ajustes -Force }

$privada = Join-Path $carpeta 'id_ed25519'
if (-not (Test-Path -LiteralPath $privada)) {
    # sin contrasena (la tarea corre sola): la protegen los permisos
    $gen = Start-Process -FilePath ssh-keygen.exe -ArgumentList "-q -t ed25519 -N `"`" -C sofos-copia -f `"$privada`"" -NoNewWindow -Wait -PassThru
    if ($gen.ExitCode -ne 0) { Deny 'ssh-keygen fallo' }
}
Set-Permisos $privada @('*S-1-5-18:F', '*S-1-5-32-544:F', "${identidad}:R")
& icacls.exe $privada /setowner $identidad | Out-Null
if ($LASTEXITCODE -ne 0) { Deny "no se pudo dejar la clave a nombre de $cuenta" }

[void][IO.Directory]::CreateDirectory($destino)
if (-not (Test-Path -LiteralPath $marca)) { [IO.File]::WriteAllText($marca, "sofos-originales-1`n") }
Set-Permisos $destino ($base + "${identidad}:(OI)(CI)M")

$accion = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$guion`" -Config `"$ajustes`""
$cuando = New-ScheduledTaskTrigger -Daily -At $hora
$opciones = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -Disable
Register-ScheduledTask -TaskName $tarea -Action $accion -Trigger $cuando -Settings $opciones -User $identidad -Password $clave -RunLevel Limited -Force | Out-Null

Write-Output "Preparado. Faltan estos pasos a mano:"
Write-Output "1. Lleve al servidor SOLO la clave publica $privada.pub y alli:"
Write-Output "     sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/autorizar-copia <archivo.pub>"
Write-Output "2. Guarde la huella del servidor y comparela con la que muestra el servidor"
Write-Output "   (ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub):"
Write-Output "     ssh-keyscan -t ed25519 $servidor | Set-Content -Encoding ascii $carpeta\known_hosts"
Write-Output "     ssh-keygen -lf $carpeta\known_hosts"
Write-Output "3. Pruebe con la tarea, no a mano: ssh rechaza la clave desde otra cuenta. Se copia TODO lo"
Write-Output "   pendiente: hagalo cuando el unico original en espera sea uno de prueba."
Write-Output "     Enable-ScheduledTask -TaskName '$tarea'"
Write-Output "     Start-ScheduledTask -TaskName '$tarea'"
Write-Output "     Get-ScheduledTaskInfo -TaskName '$tarea'    (al terminar, LastTaskResult 0)"
Write-Output "   Si falla, desactivela:"
Write-Output "     Disable-ScheduledTask -TaskName '$tarea'"

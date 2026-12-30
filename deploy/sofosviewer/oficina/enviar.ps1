# Envia un paquete ya preparado a recepcion/ del servidor (encargo 63). En el PC de la oficina:
#   .\enviar.ps1 -Paquete <carpeta del paquete> -Servidor <cuenta>@<servidor> [-Fuente <archivo original>]
# Copia a <nombre>.parcial y recien al terminar lo renombra. No publica. Sin acentos a proposito (PowerShell 5.1).
param([string]$Paquete, [string]$Servidor, [string]$Fuente)
if (-not $Paquete -or -not $Servidor) { [Console]::Error.WriteLine('Uso: enviar.ps1 -Paquete <carpeta> -Servidor <cuenta@servidor> [-Fuente <archivo>]'); exit 2 }
function Deny([string]$Motivo) { [Console]::Error.WriteLine("ERROR: $Motivo"); exit 1 }
$ErrorActionPreference = 'Stop'

if ($Servidor -notmatch '^[A-Za-z0-9_][A-Za-z0-9._-]*(@[A-Za-z0-9][A-Za-z0-9._-]*)?$') { Deny "servidor no valido: $Servidor" }
if (-not (Test-Path -LiteralPath $Paquete -PathType Container)) { Deny "no existe la carpeta $Paquete" }
$carpeta = (Resolve-Path -LiteralPath $Paquete).Path.TrimEnd('\')
$n = Split-Path -Leaf $carpeta
if ($n -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]*$' -or $n -match '\.(parcial|fuente)$' -or $n.Contains('..')) {
    Deny "el nombre de la carpeta solo admite letras, numeros, punto, guion y guion bajo: $n"
}

# Validar paquete.json y cada archivo declarado
$manifiesto = Join-Path $carpeta 'paquete.json'
if (-not (Test-Path -LiteralPath $manifiesto -PathType Leaf)) { Deny "falta paquete.json" }
try { $m = Get-Content -LiteralPath $manifiesto -Raw -Encoding UTF8 | ConvertFrom-Json } catch { Deny "paquete.json no es JSON" }
if ($m.schema -ne 'jej.viewer-package/1' -or -not $m.archivos) { Deny "paquete.json no es un paquete del visor" }
if (@(Get-ChildItem -LiteralPath $carpeta -Recurse -Force | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }).Count) {
    Deny "el paquete tiene enlaces"
}
$total = (Get-Item -LiteralPath $manifiesto).Length
foreach ($a in $m.archivos) {
    if ($a.ruta -match '(^[/\\])|(\.\.)|:') { Deny "ruta no admitida en paquete.json: $($a.ruta)" }
    $archivo = Join-Path $carpeta $a.ruta
    if (-not (Test-Path -LiteralPath $archivo -PathType Leaf)) { Deny "falta $($a.ruta)" }
    if ((Get-Item -LiteralPath $archivo).Length -ne [int64]$a.tamano_bytes) { Deny "tamano distinto: $($a.ruta)" }
    if ((Get-FileHash -LiteralPath $archivo -Algorithm SHA256).Hash.ToLower() -ne $a.sha256) { Deny "SHA-256 distinto: $($a.ruta)" }
    $total += [int64]$a.tamano_bytes
}
$original = $null
if ($Fuente) {
    if (-not (Test-Path -LiteralPath $Fuente -PathType Leaf)) { Deny "no existe el original $Fuente" }
    $original = (Resolve-Path -LiteralPath $Fuente).Path
    $total += (Get-Item -LiteralPath $original).Length
}

$recepcion = '/srv/sofosviewer/recepcion'
# Espacio en el servidor: el doble del envio mas la reserva
$datos = @(ssh $Servidor "sed -n 's/^RESERVA_GB=//p' /etc/sofosviewer-instalacion.env && df -Pk /srv/sofosviewer | tail -n 1")
if ($LASTEXITCODE -ne 0 -or $datos.Count -ne 2) { Deny "no se pudo consultar el espacio del servidor" }
$reserva = "$($datos[0])".Trim()
$campos = "$($datos[1])".Trim() -split '\s+'
if ($reserva -notmatch '^\d+$' -or $campos.Count -lt 4 -or $campos[3] -notmatch '^\d+$') { Deny "respuesta de espacio no valida" }
$libre = [int64]$campos[3] * 1024
if ($libre -lt 2 * $total + [int64]$reserva * 1GB) {
    Deny ("no hay espacio: quedan {0} GB en el servidor y se necesitan el doble del envio mas {1} GB de reserva" -f [math]::Floor($libre / 1GB), $reserva)
}

ssh $Servidor "test ! -e $recepcion/$n && test ! -e $recepcion/$n.parcial && test ! -e $recepcion/$n.fuente && test ! -e $recepcion/$n.fuente.parcial"
if ($LASTEXITCODE -ne 0) { Deny "ya hay en el servidor un envio con el nombre $n (revise $recepcion)" }

if ($original) {
    ssh $Servidor "mkdir $recepcion/$n.fuente.parcial"
    if ($LASTEXITCODE -ne 0) { Deny "no se pudo crear la carpeta del original" }
    scp $original "${Servidor}:$recepcion/$n.fuente.parcial/"
    if ($LASTEXITCODE -ne 0) { Deny "fallo la copia del original" }
    ssh $Servidor "mv $recepcion/$n.fuente.parcial $recepcion/$n.fuente"
    if ($LASTEXITCODE -ne 0) { Deny "no se pudo renombrar el original" }
}
scp -r $carpeta "${Servidor}:$recepcion/$n.parcial"
if ($LASTEXITCODE -ne 0) { Deny "fallo la copia del paquete (queda $recepcion/$n.parcial)" }
ssh $Servidor "mv $recepcion/$n.parcial $recepcion/$n"
if ($LASTEXITCODE -ne 0) { Deny "no se pudo renombrar el paquete" }
Write-Output "Enviado. En el servidor:"
$extra = ''
if ($original) { $extra = ' --guardar-fuente' }
Write-Output "  sudo sh /opt/sofosviewer/deploy/sofosviewer/instalacion/publicar $n --proyecto <CODIGO> --carpeta <carpeta> --nombre '<nombre>' --usuario <usuario>$extra"

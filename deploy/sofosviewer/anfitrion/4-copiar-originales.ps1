# Copia a la oficina los originales publicados de SOFOS Viewer (encargo 66, T13). Lo corre la tarea programada:
#   .\4-copiar-originales.ps1 -Config <copia.config.json>              copia lo pendiente y confirma
#   .\4-copiar-originales.ps1 -Config <copia.config.json> -Verificar   recalcula los SHA-256 de lo ya copiado
# A mano solo sirve -Verificar: ssh rechaza la clave desde otra cuenta.
# No borra nada: el original del servidor lo borra la cola cuando su SHA-256 coincide. Nunca sobrescribe.
# Sale con 0 (todo bien), 1 (algo fallo), 2 (uso), 3 (falta el disco o su marca), 4 (ya hay una copia en curso).
# Sin acentos a proposito (PowerShell 5.1 lee el archivo como ANSI).
param([string]$Config, [switch]$Verificar)
$ErrorActionPreference = 'Stop'

function Exit-Error([int]$Codigo, [string]$Motivo) { [Console]::Error.WriteLine("ERROR: $Motivo"); exit $Codigo }

if (-not $Config) { Exit-Error 2 'Uso: 4-copiar-originales.ps1 -Config <copia.config.json> [-Verificar]' }
try { $c = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json } catch { Exit-Error 2 "no se pudo leer $Config" }
$servidor = [string]$c.servidor
$usuario = [string]$c.usuario_servidor
$carpeta = [string]$c.carpeta
$destino = [string]$c.destino
if ($servidor -notmatch '^[A-Za-z0-9][A-Za-z0-9.-]*$') { Exit-Error 2 'config: servidor ausente o no valido' }
if ($usuario -notmatch '^[a-z_][a-z0-9_-]*$') { Exit-Error 2 'config: usuario_servidor ausente o no valido' }
if ($carpeta -notmatch '^[A-Za-z]:\\[A-Za-z0-9._\\-]+$') { Exit-Error 2 'config: carpeta ausente o no valida (sin espacios)' }
if ($destino -notmatch '^[A-Za-z]:\\[^"*?<>|:]+$') { Exit-Error 2 'config: destino ausente o no valido' }

# Otro disco que reciba la misma letra no tiene la marca: no se escribe nada en el
if (-not (Test-Path -LiteralPath (Join-Path $destino '.sofos-originales') -PathType Leaf)) {
    Exit-Error 3 "no esta el disco de originales (falta la marca .sofos-originales en $destino)"
}
try { $cerrojo = [IO.File]::Open((Join-Path $destino '.copia.lock'), 'OpenOrCreate', 'ReadWrite', 'None') }
catch { Exit-Error 4 'ya hay una copia en curso' }

$registro = Join-Path $destino 'registro_copias.csv'
$script:fallos = 0

function Add-Registro($Id, $Proyecto, $Archivo, $Bytes, $Sha, $Resultado) {
    $campos = @((Get-Date -Format 's'), $Id, $Proyecto, $Archivo, $Bytes, $Sha, $Resultado)
    $linea = (@($campos | ForEach-Object { '"' + ([string]$_).Replace('"', '""') + '"' }) -join ',') + "`r`n"
    if (-not (Test-Path -LiteralPath $registro)) { $linea = "fecha,id,proyecto,archivo,bytes,sha256,resultado`r`n" + $linea }
    [IO.File]::AppendAllText($registro, $linea, (New-Object Text.UTF8Encoding($true)))
}

function Write-Fallo($Id, $Proyecto, $Archivo, $Bytes, $Sha, [string]$Resultado, [string]$Detalle) {
    $script:fallos++
    [Console]::Error.WriteLine("ERROR $Resultado $Id $Archivo $Detalle")
    try { Add-Registro $Id $Proyecto $Archivo $Bytes $Sha $Resultado }
    catch { [Console]::Error.WriteLine('ERROR: no se pudo escribir el registro') }
}

function Get-Sha([string]$Ruta) {
    $flujo = [IO.File]::OpenRead($Ruta)
    try {
        $hash = [Security.Cryptography.SHA256]::Create().ComputeHash($flujo)
        return ([BitConverter]::ToString($hash) -replace '-', '').ToLower()
    }
    finally { $flujo.Dispose() }
}

if ($Verificar) {
    $filas = @()
    if (Test-Path -LiteralPath $registro) {
        $filas = @(Import-Csv -LiteralPath $registro -Encoding UTF8 | Where-Object { 'COPIADO', 'YA_COPIADO', 'SIN_CONFIRMAR' -ccontains $_.resultado })
    }
    $copias = @{}
    foreach ($f in $filas) { $copias[$f.archivo] = $f }
    foreach ($f in $copias.Values) {
        if (-not (Test-Path -LiteralPath $f.archivo -PathType Leaf)) { Write-Fallo $f.id $f.proyecto $f.archivo $f.bytes $f.sha256 'FALTA' }
        elseif ((Get-Sha $f.archivo) -cne $f.sha256) { Write-Fallo $f.id $f.proyecto $f.archivo $f.bytes $f.sha256 'DISTINTO' }
    }
    Write-Output ("Verificadas {0} copias; {1} con problemas." -f $copias.Count, $script:fallos)
    if ($script:fallos) { exit 1 }
    exit 0
}

$programa = Get-Command ssh -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $programa) { Exit-Error 1 'no se encuentra ssh (cliente OpenSSH de Windows)' }
$base = $carpeta.Replace('\', '/')
# sin comillas: ninguna ruta ni orden lleva espacios. La huella del servidor queda fija en known_hosts.
$opciones = "-T -i $base/id_ed25519 -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" +
    " -o UserKnownHostsFile=$base/known_hosts -o GlobalKnownHostsFile=NUL -o ConnectTimeout=30" +
    " -o ServerAliveInterval=60 $usuario@$servidor"

# Devuelve el codigo de salida. La salida va en binario a $Salida: el '>' de PowerShell 5.1 dana los binarios.
function Invoke-Ssh([string]$Orden, [IO.Stream]$Salida) {
    $info = New-Object Diagnostics.ProcessStartInfo
    $info.FileName = $programa.Source
    $info.Arguments = "$opciones $Orden"
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $proceso = [Diagnostics.Process]::Start($info)
    $errores = $proceso.StandardError.ReadToEndAsync()
    try { $proceso.StandardOutput.BaseStream.CopyTo($Salida) }
    catch { if (-not $proceso.HasExited) { $proceso.Kill() }; throw }
    $proceso.WaitForExit()
    $script:errorSsh = ($errores.Result -replace '\s+', ' ').Trim()
    return $proceso.ExitCode
}

# La clave debe llegar a la orden fija del servidor, que niega todo lo demas. Si "id" responde, no se copia.
$codigo = Invoke-Ssh 'id' (New-Object IO.MemoryStream)
if ($codigo -eq 255) {
    Write-Fallo '' '' '' '' '' 'SIN_CONEXION' $script:errorSsh
    exit 1
}
if ($codigo -ne 1 -or $script:errorSsh -cnotmatch '(^|\s)denegado(\s|$)') {
    Write-Fallo '' '' '' '' '' 'CLAVE_SIN_RESTRICCION' $script:errorSsh
    exit 1
}

$lista = New-Object IO.MemoryStream
if ((Invoke-Ssh 'listar' $lista) -ne 0) {
    Write-Fallo '' '' '' '' '' 'SIN_CONEXION' $script:errorSsh
    exit 1
}
$lineas = @([Text.Encoding]::UTF8.GetString($lista.ToArray()) -split "`n" | Where-Object { $_.Trim() })

# Lo que dice el servidor se comprueba antes de usarlo como ruta
function Test-Ficha($f) {
    $id = [string]$f.id
    $n = [string]$f.nombre
    $p = [string]$f.proyecto
    return ([string]$f.formato -ceq '1') -and
        ($id -cmatch '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$') -and
        ([string]$f.sha256 -cmatch '^[0-9a-f]{64}$') -and ([string]$f.tamano_bytes -match '^\d{1,15}$') -and
        ($p -cmatch '^[A-Z0-9][A-Z0-9._-]{0,31}$') -and (-not $p.EndsWith('.')) -and
        ($p -notmatch '^(CON|PRN|AUX|NUL|COM\d|LPT\d)(\..*)?$') -and
        ('Nubes', 'Modelos' -ccontains [string]$f.carpeta) -and
        ($n.Length -le 150) -and ($n.IndexOfAny([IO.Path]::GetInvalidFileNameChars()) -lt 0) -and
        (-not $n.StartsWith('.')) -and ($n -cmatch ('_v\d+_' + $id.Substring(0, [Math]::Min(8, $id.Length)) + '\.[a-z0-9]+$'))
}

function Copy-Original($f) {
    $id = [string]$f.id
    $sha = [string]$f.sha256
    $tamano = [int64]$f.tamano_bytes
    $proyecto = [string]$f.proyecto
    $dir = Join-Path (Join-Path (Join-Path $destino 'Proyectos') $proyecto) ([string]$f.carpeta)
    $final = Join-Path $dir ([string]$f.nombre)
    [void][IO.Directory]::CreateDirectory($dir)
    $resultado = 'YA_COPIADO'
    if (Test-Path -LiteralPath $final) {
        if ((Get-Sha $final) -cne $sha) {
            return Write-Fallo $id $proyecto $final $tamano $sha 'YA_EXISTE_DISTINTO' 'no se sobrescribe'
        }
    }
    else {
        $parcial = "$final.parcial"
        $hay = 0
        if (Test-Path -LiteralPath $parcial) { $hay = (Get-Item -LiteralPath $parcial).Length }
        if ($hay -gt $tamano) { $hay = 0 }
        $libre = (New-Object IO.DriveInfo([IO.Path]::GetPathRoot($destino))).AvailableFreeSpace
        if ($tamano - $hay -gt $libre) { return Write-Fallo $id $proyecto $final $tamano $sha 'SIN_ESPACIO' '' }
        $modo = 'Append'
        if ($hay -eq 0) { $modo = 'Create' }
        $codigo = 0
        $flujo = New-Object IO.FileStream($parcial, [IO.FileMode]$modo, [IO.FileAccess]::Write)
        try {
            if ($hay -lt $tamano) { $codigo = Invoke-Ssh "leer $id $hay" $flujo }
            $flujo.Flush($true)
        }
        finally { $flujo.Dispose() }
        # el parcial se conserva: la proxima corrida sigue desde donde quedo
        if ($codigo -ne 0) { return Write-Fallo $id $proyecto $final $tamano $sha 'CORTADA' $script:errorSsh }
        $largo = (Get-Item -LiteralPath $parcial).Length
        if ($largo -lt $tamano) { return Write-Fallo $id $proyecto $final $tamano $sha 'INCOMPLETA' '' }
        # se vuelve a leer desde el disco antes de dar el nombre final
        if ($largo -ne $tamano -or (Get-Sha $parcial) -cne $sha) {
            (New-Object IO.FileStream($parcial, [IO.FileMode]::Truncate)).Dispose()
            return Write-Fallo $id $proyecto $final $tamano $sha 'SHA_DISTINTO' 'se vuelve a bajar en la proxima corrida'
        }
        [IO.File]::Move($parcial, $final)
        $resultado = 'COPIADO'
    }
    if ((Invoke-Ssh "confirmar $id $sha" (New-Object IO.MemoryStream)) -ne 0) {
        return Write-Fallo $id $proyecto $final $tamano $sha 'SIN_CONFIRMAR' $script:errorSsh
    }
    Add-Registro $id $proyecto $final $tamano $sha $resultado
    Write-Output "$resultado $final"
}

foreach ($linea in $lineas) {
    $f = $null
    try { $f = $linea | ConvertFrom-Json } catch { }
    if ($null -eq $f -or -not (Test-Ficha $f)) {
        Write-Fallo '' '' '' '' '' 'FICHA_NO_VALIDA' ''
        continue
    }
    try { Copy-Original $f }
    catch { Write-Fallo $f.id $f.proyecto $f.nombre $f.tamano_bytes $f.sha256 'ERROR' $_.Exception.Message }
}
Write-Output ("Pendientes: {0}; con problemas: {1}." -f $lineas.Count, $script:fallos)
$cerrojo.Dispose()
if ($script:fallos) { exit 1 }
exit 0

# Empaqueta una version aprobada para el servidor (encargo 63). En el PC de la oficina, desde un arbol limpio:
#   .\empaquetar.ps1 -Commit <commit o etiqueta> -Destino <carpeta que ya existe>
# Deja sofosviewer-<commit>.tar.gz y su .sha256. Sin acentos a proposito (PowerShell 5.1).
param([string]$Commit, [string]$Destino)
if (-not $Commit -or -not $Destino) { [Console]::Error.WriteLine('Uso: empaquetar.ps1 -Commit <commit> -Destino <carpeta>'); exit 2 }
function Deny([string]$Motivo) { [Console]::Error.WriteLine("ERROR: $Motivo"); exit 1 }
if (-not (Test-Path -LiteralPath $Destino -PathType Container)) { Deny "no existe la carpeta $Destino" }
$destinoReal = (Resolve-Path -LiteralPath $Destino).Path

$raiz = git -C $PSScriptRoot rev-parse --show-toplevel
if ($LASTEXITCODE -ne 0) { Deny "no es un repositorio git" }
$cambios = git -C $raiz status --porcelain
if ($LASTEXITCODE -ne 0) { Deny "git status fallo" }
if ($cambios) { Deny "el arbol tiene cambios sin guardar: confirmelos o use un arbol limpio" }
$hash = git -C $raiz rev-parse --verify --quiet "$Commit^{commit}"
if ($LASTEXITCODE -ne 0 -or -not $hash) { Deny "no existe el commit $Commit" }

$salida = Join-Path $destinoReal "sofosviewer-$hash.tar.gz"
if (Test-Path -LiteralPath $salida) { Deny "ya existe $salida" }
git -C $raiz -c core.autocrlf=false archive --format=tar.gz -o $salida $hash
if ($LASTEXITCODE -ne 0) { Deny "git archive fallo" }
$sha = (Get-FileHash -LiteralPath $salida -Algorithm SHA256).Hash.ToLower()
[IO.File]::WriteAllText("$salida.sha256", "$sha  sofosviewer-$hash.tar.gz`n")
Write-Output "Paquete: $salida"
Write-Output "SHA-256: $sha"

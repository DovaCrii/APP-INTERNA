# Mira el anfitrion Hyper-V antes de crear el disco de SOFOS Viewer (encargo 63). SOLO LECTURA.
# En PowerShell como administrador, en el ANFITRION:  .\1-mirar.ps1 -VM <nombre de la maquina>
# Sin acentos a proposito (PowerShell 5.1 lee el archivo como ANSI).
param([string]$VM)
if (-not $VM) { [Console]::Error.WriteLine('Uso: 1-mirar.ps1 -VM <nombre>   (ver nombres con Get-VM)'); exit 2 }
$ErrorActionPreference = 'Stop'

$maquina = Get-VM -Name $VM
Write-Output "== Maquina"
Write-Output ("Nombre: {0}  Estado: {1}  Generacion: {2}" -f $maquina.Name, $maquina.State, $maquina.Generation)
$memoria = Get-VMMemory -VMName $VM
Write-Output ("Memoria: inicial {0} GB, dinamica {1}" -f [math]::Round($memoria.Startup / 1GB, 1), $memoria.DynamicMemoryEnabled)

Write-Output "== Controladoras SCSI (hasta 64 ubicaciones cada una)"
$scsi = @(Get-VMScsiController -VMName $VM)
if ($scsi.Count -eq 0) { Write-Output "NO HAY controladora SCSI: no se puede agregar el disco en caliente." }
foreach ($c in $scsi) {
    Write-Output ("Controladora {0}: ubicaciones usadas: {1}" -f $c.ControllerNumber, (@($c.Drives | ForEach-Object { $_.ControllerLocation }) -join ', '))
}

Write-Output "== Discos virtuales"
foreach ($d in @(Get-VMHardDiskDrive -VMName $VM)) {
    Write-Output ("{0} {1}:{2}  {3}" -f $d.ControllerType, $d.ControllerNumber, $d.ControllerLocation, $d.Path)
    if ($d.Path) {
        $v = Get-VHD -Path $d.Path
        Write-Output ("    tipo {0}, {1} GB, en disco {2} GB" -f $v.VhdType, [math]::Round($v.Size / 1GB, 1), [math]::Round($v.FileSize / 1GB, 1))
        # la unidad de cada disco: uno dinamico crece y puede llenarla
        if ($d.Path -match '^([A-Za-z]):') {
            $u = Get-Volume -DriveLetter $Matches[1]
            Write-Output ("    unidad {0}: libre {1} GB de {2} GB" -f $Matches[1], [math]::Round($u.SizeRemaining / 1GB, 1), [math]::Round($u.Size / 1GB, 1))
        }
        else { Write-Output "    unidad sin letra: revise su espacio libre a mano" }
    }
}

Write-Output "== Disco fisico por letra"
foreach ($p in @(Get-Partition | Where-Object { $_.DriveLetter })) {
    $disco = Get-Disk -Number $p.DiskNumber
    Write-Output ("{0}:  disco {1}  {2}  {3}" -f $p.DriveLetter, $p.DiskNumber, $disco.FriendlyName, $disco.BusType)
}

$volumen = Get-Volume -DriveLetter D
Write-Output "== Espacio en D:"
Write-Output ("Libre {0} GB de {1} GB" -f [math]::Round($volumen.SizeRemaining / 1GB, 1), [math]::Round($volumen.Size / 1GB, 1))

Write-Output "== Puntos de control y replica"
Write-Output ("Puntos de control: {0}" -f @(Get-VMSnapshot -VMName $VM).Count)
Write-Output ("Replica: {0}" -f $maquina.ReplicationState)

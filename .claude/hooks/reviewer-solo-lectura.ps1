# Hook PreToolUse (matcher Bash) del subagente reviewer: lista cerrada, fail-closed.
# Permite solo `git diff|log|status|show` y `pixi run lint|test|e2e|e2e-visor|build-visor`.
# Salida: exit 0 = permitir; exit 2 = denegar (mensaje en stderr).
$ErrorActionPreference = 'Stop'

function Deny([string]$motivo) {
    [Console]::Error.WriteLine("reviewer-solo-lectura: denegado. $motivo")
    exit 2
}

try {
    $crudo = [Console]::In.ReadToEnd()
    $datos = $crudo | ConvertFrom-Json
    if ($null -eq $datos -or $null -eq $datos.tool_input) { Deny 'Falta tool_input en la entrada del hook.' }
    $cmd = $datos.tool_input.command
    if ($cmd -isnot [string]) { Deny 'Falta tool_input.command.' }
    $cmd = $cmd.Trim()
    if ($cmd.Length -eq 0) { Deny 'Comando vacío.' }

    $detalle = ''
    if ($cmd.Length -le 200) { $detalle = " Comando: $cmd" }

    # Metacaracteres de encadenado, redirección y sustitución.
    if ($cmd -cmatch '[;&|><`\r\n]' -or $cmd.Contains('$(')) {
        Deny "Metacaracteres no permitidos (; & | > < ` $( o salto de línea); regla de .claude/agents/reviewer.md.$detalle"
    }

    $esGit = $cmd -cmatch '^git (diff|log|status|show)( |$)'
    $esPixi = $cmd -cmatch '^pixi run (lint|test|e2e|e2e-visor|build-visor)( |$)'
    if (-not ($esGit -or $esPixi)) {
        Deny "Fuera de la lista cerrada (git diff|log|status|show; pixi run lint|test|e2e|e2e-visor|build-visor).$detalle"
    }

    if ($esGit -and $cmd -cmatch '(^|\s)(--output|--ext-diff|--textconv|--exec-path)|(^|\s)-[oc](\s|$)') {
        Deny "Opción de git no permitida (--output, -o, --ext-diff, --textconv, -c, --exec-path).$detalle"
    }
    exit 0
}
catch {
    [Console]::Error.WriteLine('reviewer-solo-lectura: denegado (fail-closed) por error al evaluar la entrada.')
    exit 2
}

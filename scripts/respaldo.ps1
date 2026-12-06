<#
.SYNOPSIS
    Baja una copia de la base y de las fotos a tu disco.

.DESCRIPTION
    Ni Railway ni Cloudflare guardan un respaldo por su cuenta, y el boton
    de eliminar del admin borra el archivo de R2 de verdad. Este script
    deja una copia completa en una carpeta tuya, fuera de los dos
    proveedores.

    Las fotos se copian con "copy", no con "sync": si algo desaparece de
    R2, la copia local se queda. Un respaldo que borra lo que le borraron
    arriba no es un respaldo.

    Credenciales: las lee de .env.respaldo (ver .env.respaldo.example) o
    del entorno. Nunca viajan en la linea de comandos de docker; se pasan
    como variables heredadas.

    Necesita Docker corriendo. No instala nada: usa postgres:16-alpine,
    la misma imagen del docker-compose, y rclone/rclone.

.PARAMETER Destino
    Carpeta donde dejar el respaldo. Por defecto
    %USERPROFILE%\Respaldos\julia-en-camino, o RESPALDO_DESTINO del
    .env.respaldo. Apuntalo a OneDrive si queres una copia mas.

.PARAMETER Conservar
    Cuantos volcados de la base guardar. Por defecto 10; los mas viejos
    se borran al final.

.EXAMPLE
    .\scripts\respaldo.ps1

.EXAMPLE
    .\scripts\respaldo.ps1 -SoloBase -Destino D:\respaldos
#>
[CmdletBinding()]
param(
    [string]$Destino,
    [switch]$SoloBase,
    [switch]$SoloFotos,
    [int]$Conservar = 10
)

$ErrorActionPreference = 'Stop'

<# Windows PowerShell convierte cada linea de stderr de un .exe en un
   error, y con ErrorActionPreference = Stop eso aborta el script aunque
   el comando haya terminado bien (docker avisa de DOCKER_* en stderr,
   rclone manda el progreso ahi). Los fallos se detectan con
   $LASTEXITCODE, que es lo que de verdad importa. #>
function Invoke-Nativo {
    # Comando como arreglo, no como argumentos sueltos: asi un "-e" de
    # docker no se confunde con un parametro de esta funcion.
    param(
        [Parameter(Mandatory)][string[]]$Comando,
        [switch]$Silencioso
    )
    $exe = $Comando[0]
    $resto = @($Comando | Select-Object -Skip 1)
    $previo = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        if ($Silencioso) {
            & $exe @resto 2>&1 | Out-Null
        }
        else {
            & $exe @resto 2>&1 | ForEach-Object { Write-Host $_ }
        }
    }
    finally { $ErrorActionPreference = $previo }
}

$raiz = Split-Path -Parent $PSScriptRoot
$archivoEnv = Join-Path $raiz '.env.respaldo'

# --- Configuracion -------------------------------------------------------

$config = @{}
if (Test-Path $archivoEnv) {
    foreach ($linea in Get-Content $archivoEnv) {
        if ($linea -match '^\s*#' -or $linea -notmatch '=') { continue }
        $partes = $linea -split '=', 2
        $config[$partes[0].Trim()] = $partes[1].Trim().Trim('"')
    }
}

function Get-Valor([string]$nombre) {
    if ($config.ContainsKey($nombre) -and $config[$nombre]) { return $config[$nombre] }
    $delEntorno = [Environment]::GetEnvironmentVariable($nombre)
    if ($delEntorno) { return $delEntorno }
    return $null
}

function Assert-Valor([string]$nombre) {
    $valor = Get-Valor $nombre
    if (-not $valor) {
        throw "Falta $nombre. Copia .env.respaldo.example a .env.respaldo y completalo."
    }
    return $valor
}

if (-not $Destino) { $Destino = Get-Valor 'RESPALDO_DESTINO' }
if (-not $Destino) { $Destino = Join-Path $env:USERPROFILE 'Respaldos\julia-en-camino' }

$dirBase = Join-Path $Destino 'base'
$dirFotos = Join-Path $Destino 'fotos'

# --- Docker --------------------------------------------------------------

Invoke-Nativo -Silencioso -Comando @('docker', 'info')
if ($LASTEXITCODE -ne 0) {
    throw 'Docker no responde. Abri Docker Desktop y volve a correr esto.'
}

function Convert-ParaMontar([string]$ruta) {
    # Docker Desktop acepta C:/algo, no C:\algo, en los bind mounts.
    return (Resolve-Path $ruta).Path -replace '\\', '/'
}

$hubo = @()
# Las dos mitades son independientes: si una falla, la otra igual se
# guarda y al final se dice que fallo. Medio respaldo es mejor que nada.
$fallos = @()

try {
    # --- La base -------------------------------------------------------------

    if (-not $SoloFotos) {
        try {
            $url = Assert-Valor 'DATABASE_URL'

            if ($url -match '\.railway\.internal') {
                throw @'
Esa DATABASE_URL es la interna de Railway y solo funciona entre sus
servicios. En el dashboard, pestana Variables del Postgres, copia la
publica (DATABASE_PUBLIC_URL, termina en proxy.rlwy.net con un puerto).
'@
            }

            New-Item -ItemType Directory -Force -Path $dirBase | Out-Null
            $nombre = "julia-$(Get-Date -Format 'yyyy-MM-dd-HHmm').sql"

            Write-Host 'Volcando la base...' -ForegroundColor Cyan
            $env:RESPALDO_DB_URL = $url
            # $RESPALDO_DB_URL queda literal para la shell del contenedor:
            # asi la contrasena no aparece en la linea de comandos del host.
            $comando = "pg_dump `"`$RESPALDO_DB_URL`" --no-owner --no-privileges --file=/respaldo/$nombre"
            Invoke-Nativo -Comando @(
                'docker', 'run', '--rm',
                '-e', 'RESPALDO_DB_URL',
                '-v', "$(Convert-ParaMontar $dirBase):/respaldo",
                # La misma imagen que docker-compose: ya esta en tu maquina.
                'postgres:16-alpine', 'sh', '-c', $comando
            )

            $volcado = Join-Path $dirBase $nombre
            if ($LASTEXITCODE -ne 0 -or -not (Test-Path $volcado) -or (Get-Item $volcado).Length -eq 0) {
                # Un archivo vacio o a medias es peor que ninguno: parece
                # un respaldo y no lo es.
                if (Test-Path $volcado) { Remove-Item $volcado }
                throw 'el volcado de la base fallo (revisa la DATABASE_URL publica)'
            }

            $kb = [math]::Round((Get-Item $volcado).Length / 1KB, 1)
            $hubo += "base: $nombre ($kb KB)"

            $viejos = Get-ChildItem $dirBase -Filter 'julia-*.sql' |
                Sort-Object LastWriteTime -Descending | Select-Object -Skip $Conservar
            if ($viejos) {
                $viejos | Remove-Item
                $hubo += "se borraron $($viejos.Count) volcados viejos (se conservan $Conservar)"
            }
        }
        catch { $fallos += $_.Exception.Message }
    }

    # --- Las fotos -----------------------------------------------------------

    if (-not $SoloBase) {
        try {
            $cuenta = Assert-Valor 'R2_ACCOUNT_ID'
            $bucket = Assert-Valor 'R2_BUCKET'
            $env:RCLONE_CONFIG_R2_ACCESS_KEY_ID = Assert-Valor 'R2_ACCESS_KEY_ID'
            $env:RCLONE_CONFIG_R2_SECRET_ACCESS_KEY = Assert-Valor 'R2_SECRET_ACCESS_KEY'

            New-Item -ItemType Directory -Force -Path $dirFotos | Out-Null

            Write-Host 'Copiando las fotos...' -ForegroundColor Cyan
            Invoke-Nativo -Comando @(
                'docker', 'run', '--rm',
                '-v', "$(Convert-ParaMontar $dirFotos):/fotos",
                '-e', 'RCLONE_CONFIG_R2_TYPE=s3',
                '-e', 'RCLONE_CONFIG_R2_PROVIDER=Cloudflare',
                '-e', "RCLONE_CONFIG_R2_ENDPOINT=https://$cuenta.r2.cloudflarestorage.com",
                '-e', 'RCLONE_CONFIG_R2_NO_CHECK_BUCKET=true',
                # Sin valor: docker las hereda del entorno, asi las claves
                # no quedan en la linea de comandos del host.
                '-e', 'RCLONE_CONFIG_R2_ACCESS_KEY_ID',
                '-e', 'RCLONE_CONFIG_R2_SECRET_ACCESS_KEY',
                'rclone/rclone:latest', 'copy', "r2:$bucket", '/fotos',
                '--stats-one-line', '--stats', '5s',
                # Con una credencial mal puesta, los reintentos por defecto
                # tardan como seis minutos en rendirse. Mejor fallar rapido.
                '--retries', '1', '--low-level-retries', '3',
                '--contimeout', '20s', '--timeout', '60s'
            )

            if ($LASTEXITCODE -ne 0) {
                throw 'la copia de las fotos fallo (revisa las credenciales de R2)'
            }

            $fotos = Get-ChildItem $dirFotos -Recurse -File
            $mb = [math]::Round((($fotos | Measure-Object Length -Sum).Sum) / 1MB, 1)
            $hubo += "fotos: $($fotos.Count) archivos ($mb MB en total)"
        }
        catch { $fallos += $_.Exception.Message }
    }
}
finally {
    Remove-Item Env:RESPALDO_DB_URL -ErrorAction SilentlyContinue
    Remove-Item Env:RCLONE_CONFIG_R2_ACCESS_KEY_ID -ErrorAction SilentlyContinue
    Remove-Item Env:RCLONE_CONFIG_R2_SECRET_ACCESS_KEY -ErrorAction SilentlyContinue
}

Write-Host ''
if ($hubo) {
    Write-Host "Respaldo en $Destino" -ForegroundColor Green
    foreach ($linea in $hubo) { Write-Host "  - $linea" }
    Write-Host ''
    Write-Host 'Para restaurar la base en un Postgres vacio:' -ForegroundColor DarkGray
    Write-Host '  psql "<DATABASE_URL>" -f <archivo>.sql' -ForegroundColor DarkGray
}

if ($fallos) {
    Write-Host ''
    Write-Host 'Quedo incompleto:' -ForegroundColor Red
    foreach ($linea in $fallos) { Write-Host "  - $linea" -ForegroundColor Red }
    exit 1
}

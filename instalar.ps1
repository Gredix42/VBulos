# Instalador del verificador de vídeos para Windows (Docker Desktop).
# Uso, desde PowerShell en la carpeta del proyecto:
#   powershell -ExecutionPolicy Bypass -File .\instalar.ps1
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

function Verde($t)    { Write-Host $t -ForegroundColor Green }
function Amarillo($t) { Write-Host $t -ForegroundColor Yellow }
function Rojo($t)     { Write-Host $t -ForegroundColor Red }

Write-Host ""
Verde "== Verificador de vídeos: instalación =="
Write-Host ""

# --- 1. Docker ---
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Rojo "No encuentro Docker. Instala Docker Desktop: https://www.docker.com/products/docker-desktop/"
    exit 1
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Rojo "Docker no responde. Abre Docker Desktop, espera a que arranque y vuelve a ejecutar el instalador."
    exit 1
}

# --- 2. Configuración (.env) ---
if (-not (Test-Path ".env")) {
    $bytes = New-Object byte[] 24
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $llave = [Convert]::ToBase64String($bytes).Replace("+", "-").Replace("/", "_").TrimEnd("=")
    $contenido = (Get-Content ".env.example" -Raw) -replace "(?m)^VERIF_LLAVE=.*$", "VERIF_LLAVE=$llave"
    # Guardar con finales de línea de Linux y sin BOM
    $contenido = $contenido -replace "`r`n", "`n"
    [System.IO.File]::WriteAllText((Join-Path $PSScriptRoot ".env"), $contenido, (New-Object System.Text.UTF8Encoding($false)))
    Verde "Creado .env con una llave secreta nueva."
} else {
    Amarillo "Ya existe .env: se mantiene tu configuración."
}

$puerto = "8765"
$lineaPuerto = Select-String -Path ".env" -Pattern "^PUERTO=(.+)$"
if ($lineaPuerto) { $puerto = $lineaPuerto.Matches[0].Groups[1].Value.Trim() }

# --- 3. Construir y arrancar ---
Write-Host ""
Verde "Construyendo la imagen (la primera vez tarda varios minutos)..."
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { Rojo "Falló la construcción. Revisa el mensaje de arriba."; exit 1 }

Start-Sleep -Seconds 3
$estado = docker ps --filter "name=^verificador$" --format "{{.Status}}"
if (-not ($estado -match "Up")) {
    Rojo "El contenedor no está en marcha. Revisa los logs con:  docker logs verificador"
    exit 1
}
Verde "Contenedor en marcha."

# --- 4. Iniciar sesión en Claude ---
docker exec verificador sh -c 'test -n "${CLAUDE_CODE_OAUTH_TOKEN:-}" || test -f "${CLAUDE_CONFIG_DIR:-/root/.claude}/.credentials.json"'
if ($LASTEXITCODE -eq 0) {
    Verde "Claude ya tiene sesión iniciada."
} else {
    Write-Host ""
    Amarillo "Ahora hay que iniciar sesión con TU cuenta de Claude (plan Pro o Max)."
    Write-Host "  1. Se abrirá Claude Code dentro del contenedor."
    Write-Host "  2. Elige un tema y acepta los avisos con Enter."
    Write-Host "  3. Elige iniciar sesión con tu cuenta de Claude (suscripción), NO con API/Console."
    Write-Host "  4. Abre en tu navegador el enlace que aparece, autoriza y pega aquí el código."
    Write-Host "  5. Si pregunta si confías en la carpeta /app, responde que sí."
    Write-Host "  6. Cuando veas el cuadro para escribir, sal con  /exit"
    Write-Host "     (si no te pidió iniciar sesión, escribe antes  /login)"
    Write-Host ""
    Read-Host "Pulsa Enter para empezar" | Out-Null
    docker exec -it verificador claude
}

Write-Host ""
Verde "Comprobando que Claude responde..."
$respuesta = docker exec verificador claude -p "Responde solo con la palabra OK" 2>$null
if ($respuesta -match "OK") {
    Verde "Claude responde correctamente."
} else {
    Amarillo "Claude no ha respondido. Inicia sesión más tarde con:  docker exec -it verificador claude"
}

# --- 5. Resumen ---
Write-Host ""
Verde "== Listo =="
Write-Host "  Abre en el navegador:  http://localhost:$puerto"
Write-Host "  Desde otros dispositivos de tu red:  http://IP-DE-ESTE-PC:$puerto"
Write-Host ""
Write-Host "  Tu llave para entrar desde fuera de casa está en el archivo .env (VERIF_LLAVE)."
Write-Host ""

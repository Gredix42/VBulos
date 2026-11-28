#!/usr/bin/env bash
# Instalador del verificador de vídeos (Linux, macOS y NAS con Docker).
# Uso:  ./instalar.sh
set -euo pipefail
cd "$(dirname "$0")"

verde()  { printf '\033[32m%s\033[0m\n' "$*"; }
amarillo() { printf '\033[33m%s\033[0m\n' "$*"; }
rojo()   { printf '\033[31m%s\033[0m\n' "$*"; }

echo
verde "== Verificador de vídeos: instalación =="
echo

# --- 1. Docker y permisos -----------------------------------------------------
if ! command -v docker >/dev/null 2>&1; then
  rojo "No encuentro Docker. Instálalo primero (https://docs.docker.com/get-docker/)."
  exit 1
fi

SUDO=""
if ! docker info >/dev/null 2>&1; then
  if command -v sudo >/dev/null 2>&1 && sudo docker info >/dev/null 2>&1; then
    SUDO="sudo"
    amarillo "Tu usuario no tiene permisos de Docker: usaré sudo."
  else
    rojo "No puedo conectar con Docker. ¿Está arrancado? ¿Tu usuario tiene permisos?"
    exit 1
  fi
fi

if $SUDO docker compose version >/dev/null 2>&1; then
  DC="$SUDO docker compose"
elif command -v docker-compose >/dev/null 2>&1; then
  DC="$SUDO docker-compose"
else
  rojo "No encuentro Docker Compose (ni 'docker compose' ni 'docker-compose')."
  exit 1
fi

# --- 2. Configuración (.env) --------------------------------------------------
generar_llave() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -base64 24 | tr '+/' '-_' | tr -d '=\n'
  else
    head -c 24 /dev/urandom | base64 | tr '+/' '-_' | tr -d '=\n'
  fi
}

if [ ! -f .env ]; then
  cp .env.example .env
  LLAVE="$(generar_llave)"
  # sed portátil (GNU, BusyBox y macOS)
  sed "s|^VERIF_LLAVE=.*|VERIF_LLAVE=${LLAVE}|" .env > .env.tmp && mv .env.tmp .env
  chmod 600 .env
  verde "Creado .env con una llave secreta nueva."
else
  amarillo "Ya existe .env: se mantiene tu configuración."
fi

PUERTO="$(grep -E '^PUERTO=' .env | cut -d= -f2 | tr -d '[:space:]')"
PUERTO="${PUERTO:-8765}"
LLAVE="$(grep -E '^VERIF_LLAVE=' .env | cut -d= -f2- | tr -d '[:space:]')"

# --- 3. Construir y arrancar --------------------------------------------------
echo
verde "Construyendo la imagen (la primera vez tarda varios minutos)…"
$DC up -d --build

echo
sleep 3
if ! $SUDO docker ps --filter name=^verificador$ --format '{{.Status}}' | grep -q Up; then
  rojo "El contenedor no está en marcha. Revisa los logs con:  $SUDO docker logs verificador"
  exit 1
fi
verde "Contenedor en marcha."

# --- 4. Iniciar sesión en Claude ----------------------------------------------
tiene_sesion() {
  $SUDO docker exec verificador sh -c 'test -n "${CLAUDE_CODE_OAUTH_TOKEN:-}" || test -f "${CLAUDE_CONFIG_DIR:-/root/.claude}/.credentials.json"'
}

if tiene_sesion; then
  verde "Claude ya tiene sesión iniciada."
else
  echo
  amarillo "Ahora hay que iniciar sesión con TU cuenta de Claude (plan Pro o Max)."
  echo "  1. Se abrirá Claude Code dentro del contenedor."
  echo "  2. Elige un tema y acepta los avisos con Enter."
  echo "  3. Elige iniciar sesión con tu cuenta de Claude (suscripción), NO con API/Console."
  echo "  4. Abre en tu navegador el enlace que aparece, autoriza y pega aquí el código."
  echo "  5. Si pregunta si confías en la carpeta /app, responde que sí."
  echo "  6. Cuando veas el cuadro para escribir, sal con  /exit"
  echo "     (si no te pidió iniciar sesión, escribe antes  /login)"
  echo
  read -r -p "Pulsa Enter para empezar…" _
  $SUDO docker exec -it verificador claude || true
fi

echo
verde "Comprobando que Claude responde…"
if $SUDO docker exec verificador claude -p "Responde solo con la palabra OK" 2>/dev/null | grep -qi ok; then
  verde "Claude responde correctamente."
else
  amarillo "Claude no ha respondido. Inicia sesión más tarde con:  $SUDO docker exec -it verificador claude"
fi

# --- 5. Resumen ---------------------------------------------------------------
echo
verde "== Listo =="
echo "  Abre en el navegador:   http://IP-DE-ESTE-EQUIPO:${PUERTO}"
echo "  (en este mismo equipo:  http://localhost:${PUERTO})"
if [ -n "$LLAVE" ]; then
  echo
  echo "  Tu llave para entrar desde fuera de casa está en el archivo .env (VERIF_LLAVE)."
  echo "  Se usa una vez por dispositivo:  https://TU-DOMINIO/?llave=TU-LLAVE"
fi
echo

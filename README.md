# Verificador de vídeos

Herramienta autoalojada para **verificar los datos que se dicen en un vídeo**: un debate, una entrevista, un mitin o un vídeo de redes sociales.

Le das un enlace o un archivo y:

1. **Descarga** el vídeo (YouTube, X, Instagram, TikTok y [más de mil webs](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md) gracias a `yt-dlp`).
2. **Lo transcribe** en tu propio equipo con Whisper (`faster-whisper`), sin enviar el audio a ningún servicio.
3. **Claude** saca las afirmaciones verificables (cifras, datos, hechos) y **comprueba cada una buscando en internet**, priorizando fuentes oficiales.
4. Te muestra el vídeo con **las verificaciones sincronizadas**: marcas de colores en la línea de tiempo, tarjetas con veredicto, explicación y fuentes, la transcripción completa y un **chat** para preguntar sobre el vídeo.

Funciona con **tu propia cuenta de Claude** (plan Pro o Max) a través de Claude Code. **No necesita clave de API.**

[![Licencia: PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/licencia-PolyForm%20Noncommercial%201.0.0-blue)](LICENSE.md)

---

## Índice

- [Características](#características)
- [Requisitos](#requisitos)
- [Instalación](#instalación)
- [Iniciar sesión en Claude](#iniciar-sesión-en-claude)
- [Uso](#uso)
- [Configuración](#configuración)
- [Acceso desde fuera de casa](#acceso-desde-fuera-de-casa)
- [Actualizar, copias de seguridad y desinstalar](#actualizar-copias-de-seguridad-y-desinstalar)
- [Solución de problemas](#solución-de-problemas)
- [Privacidad y seguridad](#privacidad-y-seguridad)
- [Avisos](#avisos)
- [Licencia](#licencia)

---

## Características

- **Enlaces o archivos.** Pega una URL o sube un vídeo o audio desde tu equipo.
- **Transcripción local** con marcas de tiempo, en segundo plano, con barra de progreso.
- **Veredictos**: verdadero, mayormente verdadero, engañoso, falso o no verificable, cada uno con explicación, dato real y fuentes enlazadas.
- **Marcas en la línea de tiempo**: una marca de color por afirmación; al pulsarla, el vídeo salta a ese momento.
- **Elección de modelo** por análisis: *Mixto* (Opus elige qué verificar y Sonnet verifica), *Sonnet* u *Opus*. También puedes reverificar cualquier tarjeta con el otro modelo.
- **Chat con Claude** sobre el vídeo, con acceso a la transcripción, a las verificaciones y a internet.
- **Historial** de análisis, con opción de borrar solo el vídeo para liberar espacio y conservar la transcripción y las verificaciones.
- **Adaptada al móvil.**
- **Acceso desde fuera de casa sin pantalla de login**, con un enlace-llave secreto y límites de uso.

## Requisitos

| | |
|---|---|
| **Docker** | Docker Engine con Docker Compose v2 (`docker compose`), o Docker Desktop en Windows y macOS. Sirve también un NAS con Docker (QNAP Container Station, Synology Container Manager, Unraid…). |
| **Cuenta de Claude** | Plan **Pro o Max**. Cada persona que instale la herramienta usa su propia cuenta. |
| **Arquitectura** | x86_64 (amd64) o ARM64. |
| **RAM** | 4 GB libres recomendados (Whisper `small` usa unos 1–2 GB). |
| **Disco** | Unos 3 GB para la imagen y el modelo de Whisper, más el espacio de los vídeos que analices. |

## Instalación

### Linux, macOS o NAS

```bash
git clone https://github.com/Gredix42/VBulos.git
cd VBulos
chmod +x instalar.sh
./instalar.sh
```

### Windows (Docker Desktop)

Con Docker Desktop abierto, en PowerShell:

```powershell
git clone https://github.com/Gredix42/VBulos.git
cd VBulos
powershell -ExecutionPolicy Bypass -File .\instalar.ps1
```

### Qué hace el instalador

1. Comprueba Docker y Docker Compose. Si tu usuario no tiene permisos, usa `sudo`.
2. Crea el archivo `.env` a partir de `.env.example`, con una **llave secreta aleatoria** nueva.
3. Construye la imagen y arranca el contenedor `verificador`. La primera vez tarda varios minutos.
4. Te guía para **iniciar sesión con tu cuenta de Claude** dentro del contenedor.
5. Comprueba que Claude responde.

Cuando termine, abre `http://IP-DEL-EQUIPO:8765` (o `http://localhost:8765` en el mismo equipo).

<details>
<summary>Instalación manual, sin el instalador</summary>

```bash
cp .env.example .env
# Edita .env y pon una VERIF_LLAVE larga y aleatoria, por ejemplo la que genera:
#   openssl rand -base64 24
docker compose up -d --build
docker exec -it verificador claude   # iniciar sesión (ver la sección siguiente)
```
</details>

## Iniciar sesión en Claude

La herramienta usa **Claude Code** dentro del contenedor con **tu cuenta de Claude**. La sesión se guarda en `datos/claude/`, así que solo hay que iniciarla una vez y sobrevive a reinicios y actualizaciones.

El instalador lo hace por ti. Si necesitas hacerlo a mano:

```bash
docker exec -it verificador claude
```

1. Elige un tema de colores y acepta los avisos con Enter.
2. Elige **iniciar sesión con tu cuenta de Claude (suscripción)**, **no** la opción de API o Console.
3. Abre en tu navegador el enlace que aparece, autoriza y **pega el código** en la terminal.
4. Si pregunta si confías en la carpeta `/app`, responde que sí: es el código de esta herramienta.
5. Si llegas al cuadro para escribir sin que te haya pedido iniciar sesión, escribe `/login`.
6. Comprueba la cuenta con `/status` y sal con `/exit`.

Prueba rápida:

```bash
docker exec verificador claude -p "di hola en una frase"
```

<details>
<summary>Alternativa: token de larga duración</summary>

Si ya tienes Claude Code en otro equipo, puedes generar un token de un año con `claude setup-token` y ponerlo en `.env` como `CLAUDE_CODE_OAUTH_TOKEN=...` (quitando la `#`). Después, aplica el cambio con `docker compose up -d`.
</details>

> **Importante:** si existe la variable `ANTHROPIC_API_KEY`, Claude Code cobraría como uso de API en lugar de usar tu suscripción. La herramienta la elimina al llamar a Claude, pero no la añadas al `.env`.

## Uso

1. Pega un enlace o pulsa **Archivo**, elige el modelo y pulsa **Analizar**.
2. Verás las fases: *descargando → transcribiendo → buscando afirmaciones → verificando*. La primera vez se descarga el modelo de Whisper (unos 500 MB con `small`).
3. Las tarjetas se van rellenando a medida que Claude verifica cada afirmación.
4. Pulsa un minuto (en una tarjeta, en la transcripción, en el chat o en la barra de marcas) para saltar a ese momento del vídeo.

### ¿Qué modelo elegir?

| Modo | Para qué |
|---|---|
| **Mixto** (recomendado) | Opus elige las afirmaciones (1 consulta por vídeo) y Sonnet las verifica (1 por afirmación). Buen criterio y poco gasto. |
| **Sonnet** | Más rápido y gasta mucho menos cupo. Muy bueno con cifras concretas; menos fino con matices. |
| **Opus** | Mejor con datos sacados de contexto y comparaciones tramposas, y contrasta más fuentes. Gasta el cupo bastante más rápido. |

Cada vídeo hace **una consulta para sacar las afirmaciones y una por cada afirmación verificada**, más una por cada mensaje del chat. Todo cuenta para el límite de uso de tu plan. Si te quedas corto, usa *Sonnet* o baja `VERIF_MAX`.

## Configuración

Todo se configura en el archivo `.env`. Después de cambiarlo, aplica los cambios con `docker compose up -d`.

| Variable | Por defecto | Descripción |
|---|---|---|
| `PUERTO` | `8765` | Puerto del equipo donde se abre la web. |
| `VERIF_LLAVE` | *(aleatoria)* | Llave para entrar desde fuera de la red local. Vacía = sin protección. |
| `VERIF_MAX_DIA` | `20` | Máximo de análisis al día desde fuera de la red local. |
| `VERIF_MAX_DURACION` | `240` | Duración máxima del vídeo, en minutos. |
| `VERIF_WHISPER` | `small` | Modelo de Whisper: `tiny`, `base`, `small`, `medium`, `large-v3`. |
| `VERIF_IDIOMA` | `es` | Idioma de los vídeos. Vacío = detección automática. |
| `VERIF_MAX` | `25` | Máximo de afirmaciones a verificar por vídeo. |
| `VERIF_PARALELO` | `2` | Verificaciones simultáneas. |
| `VERIF_TIMEOUT` | `600` | Segundos máximos por consulta a Claude. |
| `CLAUDE_CODE_OAUTH_TOKEN` | *(vacío)* | Token opcional de `claude setup-token`. |
| `CLOUDFLARE_TUNNEL_TOKEN` | *(vacío)* | Token opcional del túnel de Cloudflare incluido. |

**Rendimiento de Whisper sin GPU**: con `small`, un procesador de 4 núcleos tarda aproximadamente entre un tercio y la mitad de la duración del vídeo. En procesadores modestos (NAS con Celeron o ARM) usa `base`.

## Acceso desde fuera de casa

**Desde tu red local** se entra directamente, sin llave.

**Desde fuera** la web está protegida con un **enlace-llave**, sin pantalla de login:

- Abre **una vez** en cada dispositivo `https://tu-dominio/?llave=TU-LLAVE` (la llave está en `.env`).
- El navegador la guarda durante un año y la quita de la dirección. A partir de ahí entras con `https://tu-dominio`.
- Sin la llave, la web responde `404 Not Found`, como si no existiera, y no aparece en buscadores.
- Para revocar el acceso, cambia `VERIF_LLAVE` y ejecuta `docker compose up -d`: todas las cookies anteriores dejan de valer.
- Desde fuera se aplican los límites `VERIF_MAX_DIA` y `VERIF_MAX_DURACION`.

> Nunca abras el puerto directamente en el router sin `VERIF_LLAVE`: cualquiera podría usar tu cuenta de Claude.

### Opción A: túnel de Cloudflare incluido (no abre puertos)

Requisito: un dominio gestionado en Cloudflare.

1. En [Cloudflare Zero Trust](https://one.dash.cloudflare.com) → *Networks* → *Tunnels*, crea un túnel de tipo **Cloudflared** y copia su token.
2. Pon el token en `.env` como `CLOUDFLARE_TUNNEL_TOKEN=...`.
3. En el túnel, añade una ruta pública (*Public hostname* o *Aplicación publicada*): subdominio a tu gusto y, como URL del servicio, `http://verificador:8765`.
4. Arranca con el túnel: `docker compose --profile tunel up -d`.

### Opción B: ya tienes un túnel `cloudflared` en otro contenedor

Añade una ruta a tu túnel con la URL `http://verificador:8765` y conecta tu contenedor del túnel a la red del verificador:

```bash
docker network connect vbulos_default NOMBRE-DE-TU-CONTENEDOR-CLOUDFLARED
```

El nombre de la red es el de la carpeta del proyecto en minúsculas seguido de `_default` (`vbulos_default` si clonaste en `VBulos`); lo ves con `docker network ls`. Si borras y vuelves a crear el contenedor del túnel, repite este paso.

### Opción C: proxy inverso propio (Nginx Proxy Manager, Traefik, Caddy…)

Apunta tu subdominio a `http://IP-DEL-EQUIPO:8765`. La herramienta reconoce la IP real del visitante en las cabeceras `X-Real-IP` y `X-Forwarded-For`, así que la llave funciona igual. En Nginx conviene añadir:

```nginx
client_max_body_size 4G;
proxy_read_timeout 600s;
proxy_send_timeout 600s;
proxy_request_buffering off;
```

**Límites de Cloudflare (plan gratuito):** las subidas de archivos tienen un máximo de 100 MB. Desde fuera, analiza vídeos por enlace; los archivos grandes, súbelos desde la red local.

## Actualizar, copias de seguridad y desinstalar

**Actualizar** a la última versión del repositorio:

```bash
git pull
docker compose up -d --build
```

Para actualizar solo `yt-dlp` (útil si una web deja de descargarse):

```bash
docker compose build --no-cache && docker compose up -d
```

**Copias de seguridad:** todo lo persistente está en `datos/` (análisis, modelo de Whisper y sesión de Claude) y en `.env`.

**Desinstalar:**

```bash
docker compose down --rmi local
rm -rf datos .env      # borra análisis, modelo y sesión de Claude
```

## Solución de problemas

| Síntoma | Solución |
|---|---|
| `getaddrinfo EAI_AGAIN` al construir | Fallo de DNS durante la construcción. El `docker-compose.yml` ya construye con `network: host`; si persiste, revisa el DNS del equipo (por ejemplo, si usas Pi-hole). |
| `permission denied` al usar `docker` | Tu usuario no tiene permisos: usa `sudo docker …`. El instalador lo detecta solo. |
| `docker: 'compose' is not a docker command` | Prueba con `sudo docker compose`, o instala el plugin de Compose v2. |
| La web avisa de que Claude no tiene sesión | Ejecuta `docker exec -it verificador claude` e inicia sesión. |
| Error 401 o de autenticación al verificar | La sesión ha caducado: vuelve a iniciarla con `docker exec -it verificador claude` y `/login`. |
| Error 502 a través de Cloudflare | El túnel no llega al contenedor. Usa `http://verificador:8765` como URL del servicio y conecta el contenedor del túnel a la red del verificador (opción B). |
| Un enlace no se descarga | Actualiza `yt-dlp` reconstruyendo sin caché (ver *Actualizar*). Algunos vídeos privados o con restricción de edad no se pueden descargar. |
| Se queda mucho rato en "Cargando Whisper" | La primera vez descarga el modelo. Mira el progreso con `docker logs -f verificador`. |

Para ver qué está pasando: `docker logs -f verificador`.

## Privacidad y seguridad

- **El audio se transcribe en tu equipo.** A Claude solo se le envía el **texto** de la transcripción.
- Los vídeos, transcripciones y resultados se guardan en `datos/`, en tu equipo.
- **Cada persona usa su propia cuenta de Claude.** No compartas tu carpeta `datos/claude/` ni tu `.env`: contienen tu sesión y tu llave.
- `.gitignore` y `.dockerignore` excluyen `.env` y `datos/` para que no se suban por error al repositorio ni a la imagen.
- Dentro del contenedor, Claude solo tiene permitidas las herramientas de búsqueda web. Tiene prohibido ejecutar comandos y modificar archivos.

## Avisos

- **Los veredictos los genera una IA y pueden equivocarse.** Revisa siempre las fuentes enlazadas antes de dar algo por cierto o por falso.
- La transcripción automática puede confundir nombres y cifras; la herramienta muestra la cita original para que puedas comprobarla.
- Respeta los términos de uso de las webs de las que descargues vídeos y de tu plan de Claude.
- Proyecto independiente, **sin relación con Anthropic**. *Claude* y *Claude Code* son marcas de Anthropic.

## Licencia

Este proyecto se publica bajo la **[PolyForm Noncommercial License 1.0.0](LICENSE.md)**.

En resumen (el texto que vale legalmente es el de [`LICENSE.md`](LICENSE.md)):

- ✔ **Puedes** usarlo, modificarlo y compartirlo para **fines no comerciales**: uso personal, aficiones, estudio, investigación, y en organizaciones sin ánimo de lucro, centros educativos, instituciones públicas de investigación o administraciones.
- ✔ Si lo compartes, modificado o no, debes incluir la licencia y la línea `Required Notice:` del principio de `LICENSE.md`.
- ✘ **No puedes** usarlo con **fines comerciales**: venderlo, ofrecerlo como servicio de pago, integrarlo en un producto comercial o usarlo dentro de una empresa con ánimo de lucro.

Si te interesa un uso comercial, abre un *issue* para hablarlo.

> Esta licencia no es de código abierto según la definición de la OSI, porque restringe el uso comercial. GitHub la mostrará como *"Other"*.

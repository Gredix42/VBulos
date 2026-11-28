<a id="readme-top"></a>

<p align="center">
  <img src="docs/logo.png" alt="VBulos" width="120">
</p>

<h1 align="center">VBulos</h1>

<p align="center">
  <b>Self-hosted video fact-checker · Verificador de datos en vídeos, autoalojado</b><br>
  <sub>Whisper + Claude Code · Docker</sub>
</p>

<p align="center">
  <a href="LICENSE.md"><img src="https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-blue" alt="License"></a>
  <img src="https://img.shields.io/badge/version-1.0.0-green" alt="Version 1.0.0">
  <img src="https://img.shields.io/badge/Docker-x86__64%20%7C%20ARM64-2496ED?logo=docker&logoColor=white" alt="Docker">
</p>

<p align="center">
  <b><a href="#english">🇬🇧 English</a></b> &nbsp;·&nbsp; <b><a href="#español">🇪🇸 Español</a></b>
</p>

<p align="center">
  📘 <a href="Installation-guide.pdf">Installation guide</a> · <a href="Usage-guide.pdf">Usage guide</a>
  &nbsp;&nbsp;|&nbsp;&nbsp;
  📗 <a href="Guia-de-instalacion.pdf">Guía de instalación</a> · <a href="Guia-de-uso.pdf">Guía de uso</a>
</p>

<p align="center">
  <img src="docs/captura.jpg" alt="VBulos" width="900"><br>
  <sub>Sample analysis with fictitious data · Análisis de ejemplo con datos ficticios</sub>
</p>

---

# English

A self-hosted tool to **fact-check what is said in a video**: a debate, an interview, a rally or a social media clip.

> 📘 **Full guides in English (PDF, with screenshots):** [Installation guide](Installation-guide.pdf) · [Usage guide](Usage-guide.pdf)

You give it a link or a file and it:

1. **Downloads** the video (YouTube, X, Instagram, TikTok and [over a thousand sites](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md) thanks to `yt-dlp`).
2. **Transcribes it** on your own machine with Whisper (`faster-whisper`), without sending the audio to any service.
3. **Claude** extracts the verifiable claims (figures, data, facts) and **checks each one by searching the internet**, preferring official sources.
4. Shows you the video with **the fact-checks in sync**: coloured markers on the timeline, cards with verdict, explanation and sources, the full transcript and a **chat** to ask about the video.

It works with **your own Claude account** (Pro or Max plan) through Claude Code. **No API key needed.**

> **About the interface:** the web interface is in Spanish, and by default it transcribes Spanish videos. For English videos set `VERIF_IDIOMA=en` (see [Configuration](#configuration)).

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Signing in to Claude](#signing-in-to-claude)
- [Usage](#usage)
- [Configuration](#configuration)
- [Access from outside your home](#access-from-outside-your-home)
- [Updating, backups and uninstalling](#updating-backups-and-uninstalling)
- [Troubleshooting](#troubleshooting)
- [Privacy and security](#privacy-and-security)
- [Documentation](#documentation)
- [Disclaimers](#disclaimers)
- [License](#license)

---

## Features

- **Links or files.** Paste a URL or upload a video or audio file from your computer.
- **Local transcription** with timestamps, in the background, with a progress bar.
- **Verdicts**: true, mostly true, misleading, false or unverifiable, each with an explanation, the actual figure and linked sources.
- **Timeline markers**: one coloured marker per claim; click it and the video jumps to that moment.
- **Model choice** per analysis: *Mixed* (Opus picks what to check and Sonnet checks it), *Sonnet* or *Opus*. You can also re-check any card with the other model.
- **Claude chat** about the video, with access to the transcript, the fact-checks and the internet.
- **History** of analyses, with the option to delete just the video to free space while keeping the transcript and fact-checks.
- **Mobile-friendly.**
- **Access from outside your home with no login screen**, using a secret key link and usage limits.

## Requirements

| | |
|---|---|
| **Docker** | Docker Engine with Docker Compose v2 (`docker compose`), or Docker Desktop on Windows and macOS. A NAS with Docker also works (QNAP Container Station, Synology Container Manager, Unraid…). |
| **Claude account** | **Pro or Max** plan. Each person who installs the tool uses their own account. |
| **Architecture** | x86_64 (amd64) or ARM64. |
| **RAM** | 4 GB free recommended (Whisper `small` uses about 1–2 GB). |
| **Disk** | About 3 GB for the image and the Whisper model, plus the space for the videos you analyse. |

## Installation

### Linux, macOS or NAS

```bash
git clone https://github.com/Gredix42/VBulos.git
cd VBulos
chmod +x instalar.sh
./instalar.sh
```

### Windows (Docker Desktop)

With Docker Desktop open, in PowerShell:

```powershell
git clone https://github.com/Gredix42/VBulos.git
cd VBulos
powershell -ExecutionPolicy Bypass -File .\instalar.ps1
```

### What the installer does

1. Checks Docker and Docker Compose. If your user has no permissions, it uses `sudo`.
2. Creates the `.env` file from `.env.example`, with a new **random secret key**.
3. Builds the image and starts the `verificador` container. The first time takes several minutes.
4. Guides you through **signing in with your Claude account** inside the container.
5. Checks that Claude responds.

When it finishes, open `http://DEVICE-IP:8765` (or `http://localhost:8765` on the same computer).

<details>
<summary>Manual installation, without the installer</summary>

```bash
cp .env.example .env
# Edit .env and set a long, random VERIF_LLAVE, for example the one generated by:
#   openssl rand -base64 24
docker compose up -d --build
docker exec -it verificador claude   # sign in (see next section)
```
</details>

## Signing in to Claude

The tool uses **Claude Code** inside the container with **your Claude account**. The session is saved in `datos/claude/`, so you only need to sign in once and it survives restarts and updates.

The installer does it for you. If you need to do it by hand:

```bash
docker exec -it verificador claude
```

1. Pick a colour theme and accept the notices with Enter.
2. Choose **sign in with your Claude account (subscription)**, **not** the API or Console option.
3. Open the link that appears in your browser, authorize and **paste the code** into the terminal.
4. If it asks whether you trust the `/app` folder, say yes: it's this tool's code.
5. If you reach the input box without being asked to sign in, type `/login`.
6. Check the account with `/status` and exit with `/exit`.

Quick test:

```bash
docker exec verificador claude -p "say hello in one sentence"
```

<details>
<summary>Alternative: long-lived token</summary>

If you already have Claude Code on another computer, you can generate a one-year token with `claude setup-token` and put it in `.env` as `CLAUDE_CODE_OAUTH_TOKEN=...` (removing the `#`). Then apply the change with `docker compose up -d`.
</details>

> **Important:** if the `ANTHROPIC_API_KEY` variable exists, Claude Code would bill as API usage instead of using your subscription. The tool removes it when calling Claude, but don't add it to `.env`.

## Usage

> This is a summary. The [Usage guide](Usage-guide.pdf) covers everything with screenshots.

1. Paste a link or click **Archivo** (File), choose the model and click **Analizar** (Analyse).
2. You'll see the phases: *downloading → transcribing → finding claims → checking*. The first time, the Whisper model is downloaded (about 500 MB with `small`).
3. The cards fill in as Claude checks each claim.
4. Click a timestamp (on a card, in the transcript, in the chat or on the marker bar) to jump to that moment in the video.

### Which model should I choose?

| Mode | What for |
|---|---|
| **Mixto** (Mixed, recommended) | Opus picks the claims (1 request per video) and Sonnet checks them (1 per claim). Good judgement and low usage. |
| **Sonnet** | Faster and uses much less quota. Very good with specific figures; less precise with nuance. |
| **Opus** | Better with figures taken out of context and misleading comparisons, and cross-checks more sources. Uses quota much faster. |

Each video makes **one request to extract the claims and one per claim checked**, plus one per chat message. Everything counts towards your plan's usage limit. If you run short, use *Sonnet* or lower `VERIF_MAX`.

## Configuration

Everything is set in the `.env` file. After changing it, apply the changes with `docker compose up -d`.

| Variable | Default | Description |
|---|---|---|
| `PUERTO` | `8765` | Port on your machine where the web app opens. |
| `VERIF_LLAVE` | *(random)* | Key to get in from outside the local network. Empty = no protection. |
| `VERIF_MAX_DIA` | `20` | Maximum analyses per day from outside the local network. |
| `VERIF_MAX_DURACION` | `240` | Maximum video length, in minutes. |
| `VERIF_WHISPER` | `small` | Whisper model: `tiny`, `base`, `small`, `medium`, `large-v3`. |
| `VERIF_IDIOMA` | `es` | Language of the videos (`es`, `en`…). Empty = automatic detection. |
| `VERIF_MAX` | `25` | Maximum claims to check per video. |
| `VERIF_PARALELO` | `2` | Simultaneous fact-checks. |
| `VERIF_TIMEOUT` | `600` | Maximum seconds per Claude request. |
| `CLAUDE_CODE_OAUTH_TOKEN` | *(empty)* | Optional token from `claude setup-token`. |
| `CLOUDFLARE_TUNNEL_TOKEN` | *(empty)* | Optional token for the included Cloudflare tunnel. |

**Whisper performance without a GPU**: with `small`, a 4-core CPU takes roughly between a third and half of the video's length. On modest CPUs (NAS with Celeron or ARM) use `base`.

## Access from outside your home

**From your local network** you get in directly, with no key.

**From outside**, the web app is protected with a **key link**, with no login screen:

- Open **once** on each device `https://your-domain/?llave=YOUR-KEY` (the key is in `.env`).
- The browser stores it for a year and removes it from the address. From then on you get in with `https://your-domain`.
- Without the key, the app answers `404 Not Found`, as if it didn't exist, and it doesn't show up in search engines.
- To revoke access, change `VERIF_LLAVE` and run `docker compose up -d`: all previous cookies stop working.
- The `VERIF_MAX_DIA` and `VERIF_MAX_DURACION` limits apply from outside.

> Never open the port directly on your router without `VERIF_LLAVE`: anyone could use your Claude account.

### Option A: included Cloudflare tunnel (no open ports)

Requirement: a domain managed in Cloudflare.

1. In [Cloudflare Zero Trust](https://one.dash.cloudflare.com) → *Networks* → *Tunnels*, create a **Cloudflared** tunnel and copy its token.
2. Put the token in `.env` as `CLOUDFLARE_TUNNEL_TOKEN=...`.
3. In the tunnel, add a public route (*Public hostname* or *Published application*): any subdomain you like and, as the service URL, `http://verificador:8765`.
4. Start with the tunnel: `docker compose --profile tunel up -d`.

### Option B: you already have a `cloudflared` tunnel in another container

Add a route to your tunnel with the URL `http://verificador:8765` and connect your tunnel container to the fact-checker's network:

```bash
docker network connect vbulos_default YOUR-CLOUDFLARED-CONTAINER-NAME
```

The network name is the project folder name in lowercase followed by `_default` (`vbulos_default` if you cloned into `VBulos`); check it with `docker network ls`. If you delete and recreate the tunnel container, repeat this step.

### Option C: your own reverse proxy (Nginx Proxy Manager, Traefik, Caddy…)

Point your subdomain to `http://DEVICE-IP:8765`. The tool recognises the visitor's real IP from the `X-Real-IP` and `X-Forwarded-For` headers, so the key works the same way. In Nginx it's worth adding:

```nginx
client_max_body_size 4G;
proxy_read_timeout 600s;
proxy_send_timeout 600s;
proxy_request_buffering off;
```

**Cloudflare limits (free plan):** file uploads are capped at 100 MB. From outside, analyse videos by link; upload large files from your local network.

## Updating, backups and uninstalling

**Update** to the latest version of the repository:

```bash
git pull
docker compose up -d --build
```

To update only `yt-dlp` (useful if a site stops downloading):

```bash
docker compose build --no-cache && docker compose up -d
```

**Backups:** everything persistent is in `datos/` (analyses, Whisper model and Claude session) and in `.env`.

**Uninstall:**

```bash
docker compose down --rmi local
rm -rf datos .env      # deletes analyses, model and Claude session
```

## Troubleshooting

| Symptom | Solution |
|---|---|
| `getaddrinfo EAI_AGAIN` while building | DNS failure during the build. `docker-compose.yml` already builds with `network: host`; if it persists, check the machine's DNS (for example, if you use Pi-hole). |
| `permission denied` when using `docker` | Your user has no permissions: use `sudo docker …`. The installer detects it. |
| `docker: 'compose' is not a docker command` | Try `sudo docker compose`, or install the Compose v2 plugin. |
| The app says Claude has no session | Run `docker exec -it verificador claude` and sign in. |
| 401 or authentication error when checking | The session expired: sign in again with `docker exec -it verificador claude` and `/login`. |
| 502 error through Cloudflare | The tunnel can't reach the container. Use `http://verificador:8765` as the service URL and connect the tunnel container to the fact-checker's network (option B). |
| A link won't download | Update `yt-dlp` by rebuilding without cache (see *Updating*). Some private or age-restricted videos can't be downloaded. |
| Stuck on "Cargando Whisper" (Loading Whisper) for a long time | The first time it downloads the model. Check progress with `docker logs -f verificador`. |

To see what's going on: `docker logs -f verificador`.

## Privacy and security

- **The audio is transcribed on your machine.** Only the **text** of the transcript is sent to Claude.
- Videos, transcripts and results are stored in `datos/`, on your machine.
- **Each person uses their own Claude account.** Don't share your `datos/claude/` folder or your `.env`: they contain your session and your key.
- `.gitignore` and `.dockerignore` exclude `.env` and `datos/` so they're never uploaded to the repository or the image by mistake.
- Inside the container, Claude is only allowed to use web search tools. It is not allowed to run commands or modify files.

## Documentation

- [Installation guide (PDF)](Installation-guide.pdf): installation on each system, Claude sign-in, remote access, configuration and troubleshooting.
- [Usage guide (PDF)](Usage-guide.pdf): every feature of the tool, with screenshots.

Also available in Spanish: [Guía de instalación](Guia-de-instalacion.pdf) · [Guía de uso](Guia-de-uso.pdf).

## Disclaimers

- **Verdicts are generated by an AI and can be wrong.** Always check the linked sources before taking something as true or false.
- Automatic transcription can get names and figures wrong; the tool shows the original quote so you can check it.
- Respect the terms of use of the sites you download videos from and of your Claude plan.
- Independent project, **not affiliated with Anthropic**. *Claude* and *Claude Code* are trademarks of Anthropic.

## License

This project is released under the **[PolyForm Noncommercial License 1.0.0](LICENSE.md)**.

In short (the legally binding text is the one in [`LICENSE.md`](LICENSE.md)):

- ✔ **You can** use, modify and share it for **non-commercial purposes**: personal use, hobbies, study, research, and in non-profit organisations, schools, public research institutions or government bodies.
- ✔ If you share it, modified or not, you must include the license and the `Required Notice:` line at the top of `LICENSE.md`.
- ✘ **You can't** use it for **commercial purposes**: sell it, offer it as a paid service, include it in a commercial product or use it inside a for-profit company.

If you're interested in commercial use, open an *issue* to discuss it.

> This license is not open source under the OSI definition, because it restricts commercial use. GitHub will show it as *"Other"*.

<p align="right"><a href="#readme-top">⬆ Back to top</a> · <a href="#español">🇪🇸 Leer en español</a></p>

---

# Español

Herramienta autoalojada para **verificar los datos que se dicen en un vídeo**: un debate, una entrevista, un mitin o un vídeo de redes sociales.

> 📗 **Guías completas en español (PDF, con capturas):** [Guía de instalación](Guia-de-instalacion.pdf) · [Guía de uso](Guia-de-uso.pdf)

Le das un enlace o un archivo y:

1. **Descarga** el vídeo (YouTube, X, Instagram, TikTok y [más de mil webs](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md) gracias a `yt-dlp`).
2. **Lo transcribe** en tu propio equipo con Whisper (`faster-whisper`), sin enviar el audio a ningún servicio.
3. **Claude** saca las afirmaciones verificables (cifras, datos, hechos) y **comprueba cada una buscando en internet**, priorizando fuentes oficiales.
4. Te muestra el vídeo con **las verificaciones sincronizadas**: marcas de colores en la línea de tiempo, tarjetas con veredicto, explicación y fuentes, la transcripción completa y un **chat** para preguntar sobre el vídeo.

Funciona con **tu propia cuenta de Claude** (plan Pro o Max) a través de Claude Code. **No necesita clave de API.**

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
- [Documentación](#documentación)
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

> Esto es un resumen. La [Guía de uso](Guia-de-uso.pdf) lo explica todo con capturas.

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

## Documentación

- [Guía de instalación (PDF)](Guia-de-instalacion.pdf): instalación en cada sistema, inicio de sesión en Claude, acceso desde fuera, configuración y problemas frecuentes.
- [Guía de uso (PDF)](Guia-de-uso.pdf): todas las funciones de la herramienta, con capturas.

También en inglés: [Installation guide](Installation-guide.pdf) · [Usage guide](Usage-guide.pdf).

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

<p align="right"><a href="#readme-top">⬆ Volver arriba</a> · <a href="#english">🇬🇧 Read in English</a></p>

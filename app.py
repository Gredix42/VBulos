"""
Verificador de vídeos local
---------------------------
Web local (solo accesible desde tu PC) que:
  1. Recibe un vídeo (enlace de YouTube/X/Instagram/... o archivo).
  2. Lo transcribe en segundo plano con Whisper (faster-whisper, sin conexión).
  3. Usa Claude Code (con tu suscripción, sin clave de API) para extraer
     las afirmaciones verificables y comprobarlas buscando en internet.
  4. Muestra el vídeo con las verificaciones sincronizadas y un chat con Claude.

Arranque:  python app.py   (o usa iniciar.bat / iniciar.sh)
"""

import json
import os
import re
import shutil
import subprocess
import threading
import time
import traceback
import uuid
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import hmac
import ipaddress

from flask import Flask, Response, abort, jsonify, redirect, request, send_file, send_from_directory

# ---------------------------------------------------------------------------
# Configuración (se puede cambiar con variables de entorno)
# ---------------------------------------------------------------------------
BASE = Path(__file__).resolve().parent
TRABAJOS = Path(os.environ.get("VERIF_DATOS") or (BASE / "trabajos"))
TRABAJOS.mkdir(parents=True, exist_ok=True)

CONFIG = {
    # tiny / base / small / medium / large-v3 (más grande = mejor y más lento)
    "modelo_whisper": os.environ.get("VERIF_WHISPER", "small"),
    # "es" para español; vacío = detección automática
    "idioma": os.environ.get("VERIF_IDIOMA", "es"),
    # Modelo de Claude Code (vacío = el de por defecto de tu plan). Ej: "sonnet", "opus"
    "modelo_claude": os.environ.get("VERIF_CLAUDE_MODEL", ""),
    "max_afirmaciones": int(os.environ.get("VERIF_MAX", "25")),
    "verificaciones_en_paralelo": int(os.environ.get("VERIF_PARALELO", "3")),
    "timeout_claude": int(os.environ.get("VERIF_TIMEOUT", "600")),
    "puerto": int(os.environ.get("VERIF_PUERTO", "8765")),
    # 127.0.0.1 = solo este ordenador; 0.0.0.0 = accesible desde la red local
    "host": os.environ.get("VERIF_HOST", "127.0.0.1"),
    # Llave secreta para entrar desde fuera de casa sin login:
    # se abre una vez https://tu-dominio/?llave=LA-LLAVE y queda guardada un año en el navegador.
    # Desde la red local no hace falta. Vacía = sin protección.
    "llave": os.environ.get("VERIF_LLAVE", ""),
    # Límites de seguridad por si alguien consiguiera la llave
    "max_analisis_dia": int(os.environ.get("VERIF_MAX_DIA", "20")),
    "max_duracion_min": int(os.environ.get("VERIF_MAX_DURACION", "240")),
}

# Modos de análisis: (modelo para sacar afirmaciones, modelo para verificarlas)
MODOS = {
    "mixto": ("opus", "sonnet"),
    "sonnet": ("sonnet", "sonnet"),
    "opus": ("opus", "opus"),
}
MODELOS = {"sonnet", "opus"}

VEREDICTOS = ["verdadero", "mayormente verdadero", "engañoso", "falso", "no verificable"]
FASES_FINALES = {"terminado", "error", "interrumpido"}
COOKIE_LLAVE = "verificador_llave"
EN_DOCKER = Path("/.dockerenv").exists()

app = Flask(__name__, static_folder=None)


def es_local():
    """Petición hecha desde tu red local (no a través de Cloudflare)."""
    if request.headers.get("CF-Connecting-IP") or request.headers.get("CF-Ray"):
        return False
    # Si viene por un proxy (Nginx Proxy Manager), la IP real del cliente va en estas cabeceras
    origen = (request.headers.get("X-Real-IP")
              or (request.headers.get("X-Forwarded-For") or "").split(",")[0]
              or request.remote_addr or "")
    try:
        ip = ipaddress.ip_address(origen.strip().split("%")[0])
    except ValueError:
        return False
    return ip.is_private or ip.is_loopback or ip.is_link_local


@app.before_request
def comprobar_llave():
    llave = CONFIG["llave"]
    if not llave or es_local():
        return None
    if hmac.compare_digest(request.cookies.get(COOKIE_LLAVE, ""), llave):
        return None
    if hmac.compare_digest(request.args.get("llave", ""), llave):
        # Llave correcta en el enlace: se guarda en el navegador y se quita de la dirección
        resp = redirect(request.path or "/")
        resp.set_cookie(COOKIE_LLAVE, llave, max_age=365 * 24 * 3600, httponly=True,
                        secure=request.headers.get("X-Forwarded-Proto", request.scheme) == "https",
                        samesite="Lax")
        return resp
    # Sin llave: la web "no existe"
    return Response("Not Found", 404, {"Content-Type": "text/plain", "X-Robots-Tag": "noindex"})


@app.after_request
def cabeceras(resp):
    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp

# ---------------------------------------------------------------------------
# Estado de los trabajos (en memoria + estado.json en disco)
# ---------------------------------------------------------------------------
ESTADOS = {}
LOCK = threading.RLock()
EN_CURSO = set()
SEM_WHISPER = threading.Semaphore(1)  # una transcripción a la vez (RAM/CPU)


def ruta(jid: str) -> Path:
    return TRABAJOS / jid


def id_valido(jid: str) -> bool:
    return bool(re.fullmatch(r"[a-f0-9]{12}", jid or "")) and jid in ESTADOS


def _guardar(jid):
    p = ruta(jid) / "estado.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(ESTADOS[jid], ensure_ascii=False, indent=1), encoding="utf-8")
    for _ in range(20):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:  # Windows a veces bloquea el archivo un instante
            time.sleep(0.1)


def actualizar(jid, **cambios):
    with LOCK:
        ESTADOS[jid].update(cambios)
        _guardar(jid)


def mutar(jid, fn):
    with LOCK:
        fn(ESTADOS[jid])
        _guardar(jid)


def copia(jid):
    with LOCK:
        return json.loads(json.dumps(ESTADOS[jid]))


def cargar_trabajos():
    for d in TRABAJOS.iterdir():
        f = d / "estado.json"
        if not d.is_dir() or not f.exists():
            continue
        try:
            e = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if e.get("fase") not in FASES_FINALES:
            e["fase"] = "interrumpido"
            e["mensaje"] = "El programa se cerró mientras se analizaba. Pulsa «Reanudar»."
        for v in e.get("verificaciones") or []:
            if v.get("estado") == "verificando":
                v["estado"] = "pendiente"
        e["chat_ocupado"] = False
        ESTADOS[d.name] = e


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def mmss(t):
    t = int(max(0, t or 0))
    h, m, s = t // 3600, (t % 3600) // 60, t % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def formatear_transcripcion(segs):
    return "\n".join(f"[{mmss(s['inicio'])}] {s['texto']}" for s in segs)


def leer_transcripcion(jid):
    f = ruta(jid) / "transcripcion.json"
    if not f.exists():
        return []
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return []


def guardar_transcripcion(jid, segs):
    f = ruta(jid) / "transcripcion.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(segs, ensure_ascii=False), encoding="utf-8")
    for _ in range(20):
        try:
            os.replace(tmp, f)
            return
        except PermissionError:
            time.sleep(0.1)


def extraer_json(texto):
    """Saca el primer JSON válido de la respuesta de Claude."""
    texto = (texto or "").strip()
    candidatos = []
    m = re.search(r"```(?:json)?\s*(.*?)```", texto, re.S)
    if m:
        candidatos.append(m.group(1).strip())
    candidatos.append(texto)
    decodificador = json.JSONDecoder()
    for c in candidatos:
        try:
            return json.loads(c)
        except Exception:
            pass
        # el primer { o [ que abra un JSON válido completo es el exterior
        for i, ch in enumerate(c):
            if ch in "[{":
                try:
                    obj, _ = decodificador.raw_decode(c[i:])
                    return obj
                except Exception:
                    continue
    raise ValueError("La respuesta de Claude no contenía JSON válido:\n" + texto[:400])


# ---------------------------------------------------------------------------
# Claude Code (modo no interactivo, usa tu suscripción)
# ---------------------------------------------------------------------------
def claude_disponible():
    return shutil.which("claude")


def claude_con_sesion():
    """Indica si parece haber una sesión de Claude iniciada (token o credenciales guardadas)."""
    if os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        return True
    carpeta = Path(os.environ.get("CLAUDE_CONFIG_DIR") or (Path.home() / ".claude"))
    return (carpeta / ".credentials.json").exists()


def claude(entrada, herramientas=None, prohibidas=None, sesion=None, cwd=None, modelo=None):
    exe = claude_disponible()
    if not exe:
        raise RuntimeError("No encuentro el comando 'claude'. Instala Claude Code e inicia sesión (ver README).")
    cmd = [exe, "-p", "Sigue las instrucciones que recibes por la entrada estandar.",
           "--output-format", "json"]
    if sesion:
        cmd += ["--resume", sesion]
    modelo = modelo or CONFIG["modelo_claude"]
    if modelo:
        cmd += ["--model", modelo]
    if herramientas:
        cmd += ["--allowedTools", ",".join(herramientas)]
    cmd += ["--disallowedTools", ",".join(["Bash", "Edit", "Write", "NotebookEdit"] + (prohibidas or []))]

    entorno = dict(os.environ)
    # Muy importante: si existe esta variable, Claude Code cobraría como API en vez de usar tu suscripción
    entorno.pop("ANTHROPIC_API_KEY", None)

    try:
        r = subprocess.run(cmd, input=entrada, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=CONFIG["timeout_claude"], cwd=cwd, env=entorno)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Claude tardó más de {CONFIG['timeout_claude']} s y se canceló.")

    salida = (r.stdout or "").strip()
    datos = None
    try:
        datos = json.loads(salida)
    except Exception:
        # por si saliera más de una línea JSON, nos quedamos con la última que sea el resultado
        for linea in reversed(salida.splitlines()):
            try:
                datos = json.loads(linea)
                break
            except Exception:
                continue
    if not isinstance(datos, dict):
        detalle = (r.stderr or salida or "sin salida").strip()[:600]
        raise RuntimeError(f"Claude Code no devolvió una respuesta válida (código {r.returncode}): {detalle}")
    if datos.get("is_error"):
        raise RuntimeError("Claude Code devolvió un error: " + str(datos.get("result") or datos.get("subtype")))
    return datos.get("result", ""), datos.get("session_id")


# ---------------------------------------------------------------------------
# Paso 1: descarga
# ---------------------------------------------------------------------------
def descargar(jid, url):
    import yt_dlp

    d = ruta(jid)
    ultimo = {"p": -5}

    def gancho(h):
        if h.get("status") == "downloading":
            total = h.get("total_bytes") or h.get("total_bytes_estimate")
            if total:
                p = round(h.get("downloaded_bytes", 0) / total * 100, 1)
                if p - ultimo["p"] >= 1:
                    ultimo["p"] = p
                    actualizar(jid, progreso=min(p, 99))

    if shutil.which("ffmpeg"):
        formato = "bv*[height<=720][ext=mp4]+ba[ext=m4a]/b[height<=720][ext=mp4]/bv*[height<=720]+ba/b"
    else:
        formato = "b[ext=mp4]/b"

    opciones = {
        "outtmpl": str(d / "video.%(ext)s"),
        "format": formato,
        "merge_output_format": "mp4",
        "noplaylist": True,
        "progress_hooks": [gancho],
        "quiet": True,
        "no_warnings": True,
        "max_filesize": 3 * 1024 ** 3,  # 3 GB como mucho
    }
    with yt_dlp.YoutubeDL(opciones) as ydl:
        info = ydl.extract_info(url, download=False)
        duracion = (info or {}).get("duration") or 0
        if duracion > CONFIG["max_duracion_min"] * 60:
            raise RuntimeError(f"El vídeo dura {mmss(duracion)} y el máximo es de "
                               f"{CONFIG['max_duracion_min']} minutos (VERIF_MAX_DURACION).")
        info = ydl.process_ie_result(info, download=True)

    archivos = [p for p in d.glob("video.*") if p.suffix not in (".part", ".ytdl", ".tmp")]
    if not archivos:
        raise RuntimeError("No se pudo descargar el vídeo.")
    archivos.sort(key=lambda p: p.stat().st_size, reverse=True)
    return archivos[0], (info or {}).get("title")


# ---------------------------------------------------------------------------
# Paso 2: transcripción con Whisper
# ---------------------------------------------------------------------------
_modelo = None
_modelo_lock = threading.Lock()


def modelo_whisper():
    global _modelo
    with _modelo_lock:
        if _modelo is None:
            from faster_whisper import WhisperModel
            dispositivo, tipo = "cpu", "int8"
            try:
                import ctranslate2
                if ctranslate2.get_cuda_device_count() > 0:
                    dispositivo, tipo = "cuda", "float16"
            except Exception:
                pass
            try:
                _modelo = WhisperModel(CONFIG["modelo_whisper"], device=dispositivo, compute_type=tipo)
            except Exception:
                _modelo = WhisperModel(CONFIG["modelo_whisper"], device="cpu", compute_type="int8")
        return _modelo


def cargar_audio(video: Path):
    """Extrae el audio con ffmpeg (16 kHz, mono) y lo devuelve como array para Whisper.
    Así no dependemos de PyAV, que en versiones nuevas es incompatible con faster-whisper."""
    import numpy as np
    exe = shutil.which("ffmpeg")
    if not exe:
        return str(video)  # sin ffmpeg, que lo intente faster-whisper por su cuenta
    cmd = [exe, "-nostdin", "-loglevel", "error", "-i", str(video),
           "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        detalle = r.stderr.decode("utf-8", errors="replace").strip()[-400:]
        raise RuntimeError(f"ffmpeg no pudo leer el audio del vídeo: {detalle}")
    audio = np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768.0
    if audio.size == 0:
        raise RuntimeError("El vídeo no tiene pista de audio.")
    return audio


def transcribir(jid, video: Path):
    actualizar(jid, mensaje="Extrayendo el audio…")
    audio = cargar_audio(video)
    actualizar(jid, mensaje=f"Cargando Whisper ({CONFIG['modelo_whisper']}). La primera vez descarga el modelo…")
    modelo = modelo_whisper()
    actualizar(jid, mensaje="Transcribiendo…")
    segmentos, info = modelo.transcribe(audio, language=CONFIG["idioma"] or None,
                                        vad_filter=True, beam_size=5)
    duracion = info.duration or 1
    if duracion > CONFIG["max_duracion_min"] * 60:
        raise RuntimeError(f"El vídeo dura {mmss(duracion)} y el máximo es de "
                           f"{CONFIG['max_duracion_min']} minutos (VERIF_MAX_DURACION).")
    lista, ultimo = [], time.time()
    for s in segmentos:
        texto = s.text.strip()
        if texto:
            lista.append({"inicio": round(s.start, 2), "fin": round(s.end, 2), "texto": texto})
        if time.time() - ultimo > 2:
            ultimo = time.time()
            guardar_transcripcion(jid, lista)
            actualizar(jid, progreso=round(min(99, s.end / duracion * 100), 1), n_segmentos=len(lista),
                       mensaje=f"Transcribiendo… {mmss(s.end)} de {mmss(duracion)}")
    guardar_transcripcion(jid, lista)
    actualizar(jid, progreso=100, n_segmentos=len(lista), transcripcion_completa=True, duracion=duracion)
    return lista


# ---------------------------------------------------------------------------
# Paso 3: extraer afirmaciones verificables
# ---------------------------------------------------------------------------
def extraer_afirmaciones(jid, segs):
    e = copia(jid)
    entrada = f"""Eres un verificador de datos (fact-checker) riguroso e imparcial.
Abajo tienes la transcripción automática de un vídeo, con marcas de tiempo [MM:SS] o [H:MM:SS].
La transcripción puede tener errores (nombres o cifras mal oídas).

Título o fuente del vídeo: {e.get('titulo') or e.get('fuente')}

TAREA: identifica las afirmaciones FACTUALES y VERIFICABLES: datos, cifras, estadísticas, porcentajes,
hechos concretos, referencias a leyes, informes o votaciones, y comparaciones con números.
Ignora opiniones, promesas, valoraciones, insultos y preguntas.

Reglas:
- Como máximo {CONFIG['max_afirmaciones']} afirmaciones. Si hay más, prioriza las más concretas y relevantes.
- Si una afirmación se repite, inclúyela una sola vez (la primera vez que aparece).
- Si por el contexto se sabe quién habla (nombre, partido, cargo, "moderador"), indícalo. Si no, pon "Desconocido".
- "t" es el segundo del vídeo donde empieza la afirmación (usa las marcas de tiempo; conviértelas a segundos).
- "afirmacion" debe ser una frase clara y autocontenida que se pueda verificar sin ver el vídeo
  (incluye el ámbito y la fecha si se deducen: país, año, etc.).

Responde SOLO con un array JSON, sin ningún texto antes ni después, con este formato:
[{{"t": 123, "quien": "…", "afirmacion": "…", "cita": "frase literal de la transcripción", "tema": "economía/empleo/vivienda/…"}}]
Si no hay ninguna afirmación verificable, responde [].

TRANSCRIPCIÓN:
{formatear_transcripcion(segs)}
"""
    texto, _ = claude(entrada, prohibidas=["WebSearch", "WebFetch"], cwd=str(ruta(jid)),
                      modelo=e.get("modelo_extraccion"))
    datos = extraer_json(texto)
    if isinstance(datos, dict):
        datos = datos.get("afirmaciones") or []
    afirmaciones = []
    for a in datos if isinstance(datos, list) else []:
        if not isinstance(a, dict) or not a.get("afirmacion"):
            continue
        try:
            t = float(a.get("t") or 0)
        except Exception:
            t = 0.0
        afirmaciones.append({
            "t": t,
            "quien": str(a.get("quien") or "Desconocido"),
            "afirmacion": str(a["afirmacion"]),
            "cita": str(a.get("cita") or ""),
            "tema": str(a.get("tema") or ""),
            "estado": "pendiente",
            "resultado": None,
            "error": None,
        })
    afirmaciones.sort(key=lambda x: x["t"])
    return afirmaciones[: CONFIG["max_afirmaciones"]]


# ---------------------------------------------------------------------------
# Paso 4: verificar cada afirmación (con búsqueda web)
# ---------------------------------------------------------------------------
def verificar(jid, i, segs, modelo=None):
    mutar(jid, lambda e: e["verificaciones"][i].update(estado="verificando", error=None))
    e = copia(jid)
    v = e["verificaciones"][i]
    modelo = modelo or e.get("modelo_verificacion") or CONFIG["modelo_claude"] or None
    contexto = [s for s in segs if v["t"] - 40 <= s["inicio"] <= v["t"] + 80]
    entrada = f"""Eres un verificador de datos (fact-checker) riguroso e imparcial. La fecha de hoy es {date.today().isoformat()}.
Verifica esta afirmación dicha en un vídeo.

AFIRMACIÓN: {v['afirmacion']}
DICHA POR: {v['quien']}
CITA (transcripción automática, puede tener errores): "{v['cita']}"
MOMENTO DEL VÍDEO: {mmss(v['t'])}

CONTEXTO (fragmento de la transcripción alrededor):
{formatear_transcripcion(contexto)}

INSTRUCCIONES:
1. Busca en internet con WebSearch y abre las fuentes con WebFetch para comprobar los datos.
2. Prioriza fuentes oficiales y primarias (INE, BOE, Eurostat, Banco de España, ministerios, SEPE,
   Seguridad Social, organismos internacionales) y después verificadores y medios de referencia
   (Maldita, Newtral, EFE Verifica…).
3. Ten en cuenta a qué fecha o periodo se refiere el dato y si la comparación es justa.
4. No inventes fuentes: incluye SOLO URLs que hayas consultado de verdad.
5. Sé imparcial: aplica el mismo rigor a cualquier persona o partido.

Elige UN veredicto: "verdadero", "mayormente verdadero", "engañoso", "falso" o "no verificable".

Responde SOLO con un objeto JSON, sin texto antes ni después:
{{"veredicto": "…", "resumen": "una frase con la conclusión", "explicacion": "2-5 frases con lo que dicen los datos reales", "dato_real": "el dato correcto con su fecha, si aplica", "fuentes": [{{"titulo": "…", "url": "https://…"}}]}}
"""
    try:
        texto, _ = claude(entrada, herramientas=["WebSearch", "WebFetch"], cwd=str(ruta(jid)),
                          modelo=modelo)
        r = extraer_json(texto)
        if isinstance(r, list):
            r = r[0] if r else {}
        if not isinstance(r, dict):
            raise ValueError("Formato de respuesta inesperado")
        ver = str(r.get("veredicto", "")).strip().lower()
        r["veredicto"] = ver if ver in VEREDICTOS else "no verificable"
        fuentes = []
        for f in r.get("fuentes") or []:
            if isinstance(f, dict) and str(f.get("url", "")).startswith(("http://", "https://")):
                fuentes.append({"titulo": str(f.get("titulo") or f["url"]), "url": f["url"]})
        r["fuentes"] = fuentes
        r["modelo"] = modelo or "predeterminado"
        mutar(jid, lambda e: e["verificaciones"][i].update(estado="hecho", resultado=r, error=None))
    except Exception as exc:
        mutar(jid, lambda e: e["verificaciones"][i].update(estado="error", error=str(exc)[:600]))

    def progreso(e):
        vs = e["verificaciones"]
        hechas = sum(1 for x in vs if x["estado"] in ("hecho", "error"))
        e["progreso"] = round(hechas / max(1, len(vs)) * 100, 1)
        if e.get("fase") == "verificando":
            e["mensaje"] = f"Verificando afirmaciones… {hechas} de {len(vs)}"
    mutar(jid, progreso)


# ---------------------------------------------------------------------------
# Proceso completo (se puede reanudar: salta lo que ya está hecho)
# ---------------------------------------------------------------------------
def proceso(jid):
    with LOCK:
        if jid in EN_CURSO:
            return
        EN_CURSO.add(jid)
    try:
        e = copia(jid)

        if e.get("video_borrado") and not e.get("transcripcion_completa"):
            raise RuntimeError("El vídeo se borró antes de terminar la transcripción. Crea un análisis nuevo.")
        if not e.get("video"):
            actualizar(jid, fase="descargando", progreso=0, mensaje="Descargando vídeo…")
            video, titulo = descargar(jid, e["fuente"])
            actualizar(jid, video=video.name, titulo=titulo or e.get("titulo") or e["fuente"])

        e = copia(jid)
        if not e.get("transcripcion_completa"):
            actualizar(jid, fase="transcribiendo", progreso=0,
                       mensaje="En cola: esperando a que termine otra transcripción…")
            with SEM_WHISPER:
                transcribir(jid, ruta(jid) / e["video"])

        segs = leer_transcripcion(jid)
        if not segs:
            raise RuntimeError("No se ha detectado voz en el vídeo.")

        if copia(jid).get("verificaciones") is None:
            actualizar(jid, fase="extrayendo", progreso=0,
                       mensaje="Claude está buscando las afirmaciones verificables…")
            afirmaciones = extraer_afirmaciones(jid, segs)
            actualizar(jid, verificaciones=afirmaciones)

        pendientes = [i for i, v in enumerate(copia(jid)["verificaciones"])
                      if v["estado"] in ("pendiente", "verificando", "error")]
        actualizar(jid, fase="verificando", mensaje="Verificando afirmaciones…")
        if pendientes:
            with ThreadPoolExecutor(max_workers=CONFIG["verificaciones_en_paralelo"]) as ex:
                list(ex.map(lambda i: verificar(jid, i, segs), pendientes))

        n = len(copia(jid)["verificaciones"])
        actualizar(jid, fase="terminado", progreso=100,
                   mensaje=f"Análisis completado: {n} afirmaciones revisadas." if n
                   else "Análisis completado: no se encontraron afirmaciones verificables.")
    except Exception as exc:
        traceback.print_exc()
        actualizar(jid, fase="error", mensaje=str(exc)[:800])
    finally:
        with LOCK:
            EN_CURSO.discard(jid)


def lanzar(jid):
    threading.Thread(target=proceso, args=(jid,), daemon=True).start()


# ---------------------------------------------------------------------------
# Chat con Claude sobre el vídeo
# ---------------------------------------------------------------------------
def contexto_chat(jid, pregunta):
    e = copia(jid)
    segs = leer_transcripcion(jid)
    resumen = []
    for v in e.get("verificaciones") or []:
        r = v.get("resultado") or {}
        resumen.append({
            "momento": mmss(v["t"]), "quien": v["quien"], "afirmacion": v["afirmacion"],
            "veredicto": r.get("veredicto") or v["estado"], "resumen": r.get("resumen"),
            "fuentes": [f["url"] for f in r.get("fuentes") or []],
        })
    historial = "\n".join(f"{'Usuario' if m['rol'] == 'usuario' else 'Asistente'}: {m['texto']}"
                          for m in e.get("chat", [])[:-1] if m["rol"] in ("usuario", "claude"))
    return f"""Eres el asistente de un verificador de vídeos que funciona en el ordenador del usuario.
Responde siempre en español, de forma clara y concisa. Sé imparcial y riguroso.
Tienes la transcripción automática de un vídeo (puede tener errores) y las verificaciones ya hechas.
Puedes buscar en internet con WebSearch y WebFetch si hace falta; cita las fuentes con su URL.
Cuando menciones un momento del vídeo, escríbelo así: [MM:SS] (o [H:MM:SS]) para que sea clicable.

TÍTULO: {e.get('titulo') or e.get('fuente')}

TRANSCRIPCIÓN:
{formatear_transcripcion(segs)}

VERIFICACIONES HECHAS (JSON):
{json.dumps(resumen, ensure_ascii=False)}

{('CONVERSACIÓN ANTERIOR:' + chr(10) + historial) if historial else ''}

PREGUNTA DEL USUARIO: {pregunta}
"""


# ---------------------------------------------------------------------------
# Rutas web
# ---------------------------------------------------------------------------
@app.get("/")
def inicio():
    return send_from_directory(BASE, "index.html")


@app.get("/api/config")
def api_config():
    datos = {k: v for k, v in CONFIG.items() if k != "llave"}
    return jsonify({
        "claude": bool(claude_disponible()),
        "sesion_claude": claude_con_sesion(),
        "en_docker": EN_DOCKER,
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "api_key_en_entorno": bool(os.environ.get("ANTHROPIC_API_KEY")),
        **datos,
    })


@app.get("/api/trabajos")
def api_lista():
    with LOCK:
        lista = [{"id": k, "titulo": v.get("titulo") or v.get("fuente"), "fase": v.get("fase"),
                  "creado": v.get("creado", 0)} for k, v in ESTADOS.items()]
    lista.sort(key=lambda x: x["creado"], reverse=True)
    return jsonify(lista)


@app.post("/api/trabajos")
def api_nuevo():
    url = (request.form.get("url") or "").strip()
    archivo = request.files.get("archivo")
    if archivo and archivo.filename:
        url = ""
    elif not url:
        return jsonify({"error": "Pon un enlace o elige un archivo de vídeo."}), 400
    elif not re.match(r"^https?://", url, re.I):
        return jsonify({"error": "El enlace debe empezar por http:// o https://"}), 400

    if not es_local():
        hace_un_dia = time.time() - 24 * 3600
        with LOCK:
            recientes = sum(1 for e in ESTADOS.values() if e.get("creado", 0) > hace_un_dia)
        if recientes >= CONFIG["max_analisis_dia"]:
            return jsonify({"error": f"Límite de {CONFIG['max_analisis_dia']} análisis al día alcanzado. "
                                     "Desde casa no hay límite."}), 429

    modo = (request.form.get("modo") or "mixto").strip().lower()
    if modo not in MODOS:
        modo = "mixto"
    m_extraccion, m_verificacion = MODOS[modo]

    jid = uuid.uuid4().hex[:12]
    d = ruta(jid)
    d.mkdir(parents=True)
    estado = {
        "id": jid, "creado": time.time(), "fuente": url, "titulo": url, "video": None,
        "fase": "en cola", "progreso": 0, "mensaje": "En cola…", "n_segmentos": 0,
        "transcripcion_completa": False, "duracion": None, "verificaciones": None,
        "chat": [], "chat_sesion": None, "chat_ocupado": False,
        "modo": modo, "modelo_extraccion": m_extraccion, "modelo_verificacion": m_verificacion,
    }
    if archivo and archivo.filename:
        ext = Path(archivo.filename).suffix.lower()
        if not re.fullmatch(r"\.[a-z0-9]{1,5}", ext):
            ext = ".mp4"
        archivo.save(d / f"video{ext}")
        estado.update(video=f"video{ext}", fuente=archivo.filename, titulo=Path(archivo.filename).stem)

    with LOCK:
        ESTADOS[jid] = estado
        _guardar(jid)
    lanzar(jid)
    return jsonify(copia(jid))


@app.get("/api/trabajos/<jid>")
def api_estado(jid):
    if not id_valido(jid):
        abort(404)
    e = copia(jid)
    f = ruta(jid) / e["video"] if e.get("video") else None
    e["video_bytes"] = f.stat().st_size if f and f.exists() else 0
    return jsonify(e)


@app.delete("/api/trabajos/<jid>/video")
def api_borrar_video(jid):
    """Borra solo el vídeo para liberar espacio; se conservan transcripción y verificaciones."""
    if not id_valido(jid):
        abort(404)
    e = copia(jid)
    if not e.get("transcripcion_completa"):
        return jsonify({"error": "Espera a que termine la transcripción antes de borrar el vídeo."}), 409
    if e.get("video"):
        try:
            (ruta(jid) / e["video"]).unlink(missing_ok=True)
        except OSError as exc:
            return jsonify({"error": f"No se pudo borrar el vídeo: {exc}"}), 500
    actualizar(jid, video_borrado=True)
    e = copia(jid)
    e["video_bytes"] = 0
    return jsonify(e)


@app.delete("/api/trabajos/<jid>")
def api_borrar(jid):
    if not id_valido(jid):
        abort(404)
    if jid in EN_CURSO:
        return jsonify({"error": "Espera a que termine el análisis para borrarlo."}), 409
    with LOCK:
        ESTADOS.pop(jid, None)
    shutil.rmtree(ruta(jid), ignore_errors=True)
    return jsonify({"ok": True})


@app.get("/api/trabajos/<jid>/transcripcion")
def api_transcripcion(jid):
    if not id_valido(jid):
        abort(404)
    return jsonify(leer_transcripcion(jid))


@app.get("/api/trabajos/<jid>/video")
def api_video(jid):
    if not id_valido(jid):
        abort(404)
    nombre = copia(jid).get("video")
    if not nombre or not (ruta(jid) / nombre).exists():
        abort(404)
    return send_file(ruta(jid) / nombre, conditional=True)


@app.post("/api/trabajos/<jid>/reanudar")
def api_reanudar(jid):
    if not id_valido(jid):
        abort(404)
    actualizar(jid, fase="en cola", mensaje="Reanudando…")
    lanzar(jid)
    return jsonify(copia(jid))


@app.post("/api/trabajos/<jid>/verificaciones/<int:i>/reintentar")
def api_reintentar(jid, i):
    if not id_valido(jid):
        abort(404)
    vs = copia(jid).get("verificaciones") or []
    if not 0 <= i < len(vs):
        abort(404)
    if vs[i]["estado"] == "verificando":
        return jsonify({"error": "Ya se está verificando."}), 409
    modelo = ((request.get_json(silent=True) or {}).get("modelo") or "").strip().lower()
    modelo = modelo if modelo in MODELOS else None
    segs = leer_transcripcion(jid)
    mutar(jid, lambda e: e["verificaciones"][i].update(estado="pendiente"))
    threading.Thread(target=verificar, args=(jid, i, segs, modelo), daemon=True).start()
    return jsonify(copia(jid))


@app.post("/api/trabajos/<jid>/chat")
def api_chat(jid):
    if not id_valido(jid):
        abort(404)
    datos = request.get_json(silent=True) or {}
    pregunta = (datos.get("mensaje") or "").strip()
    modelo = (datos.get("modelo") or "").strip().lower()
    modelo = modelo if modelo in MODELOS else None
    if not pregunta:
        return jsonify({"error": "Escribe una pregunta."}), 400
    if not leer_transcripcion(jid):
        return jsonify({"error": "Todavía no hay transcripción de este vídeo."}), 400
    with LOCK:
        if ESTADOS[jid].get("chat_ocupado"):
            return jsonify({"error": "Claude todavía está respondiendo a la pregunta anterior."}), 409
        ESTADOS[jid]["chat_ocupado"] = True
        ESTADOS[jid]["chat"].append({"rol": "usuario", "texto": pregunta, "t": time.time()})
        _guardar(jid)

    # Se responde en segundo plano: así no se corta si tarda (Cloudflare corta a los 100 s)
    threading.Thread(target=responder_chat, args=(jid, pregunta, modelo), daemon=True).start()
    return jsonify(copia(jid))


def responder_chat(jid, pregunta, modelo=None):
    sesion = copia(jid).get("chat_sesion")
    try:
        texto, sid = None, None
        if sesion:
            try:
                texto, sid = claude(pregunta, herramientas=["WebSearch", "WebFetch"],
                                    sesion=sesion, cwd=str(ruta(jid)), modelo=modelo)
            except Exception:
                texto = None  # la sesión puede haber caducado: empezamos de nuevo con contexto
        if texto is None:
            texto, sid = claude(contexto_chat(jid, pregunta), herramientas=["WebSearch", "WebFetch"],
                                modelo=modelo,
                                cwd=str(ruta(jid)))
        mutar(jid, lambda e: (e["chat"].append({"rol": "claude", "texto": texto, "t": time.time(),
                                                "modelo": modelo or CONFIG["modelo_claude"] or "predeterminado"}),
                              e.update(chat_sesion=sid or e.get("chat_sesion"))))
    except Exception as exc:
        mutar(jid, lambda e: e["chat"].append({"rol": "error", "texto": str(exc)[:600], "t": time.time()}))
    finally:
        actualizar(jid, chat_ocupado=False)


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    cargar_trabajos()
    direccion = f"http://127.0.0.1:{CONFIG['puerto']}"
    print(f"\n  Verificador de vídeos en marcha: {direccion}\n")
    if EN_DOCKER and not claude_con_sesion():
        print("  Claude todavía no tiene sesión iniciada. Ejecuta:  docker exec -it verificador claude\n")
    if CONFIG["host"] != "127.0.0.1":
        if EN_DOCKER:
            print("  Desde otros dispositivos de tu red: http://IP-DE-ESTE-EQUIPO:PUERTO "
                  "(el puerto publicado en docker-compose.yml, 8765 por defecto)")
        else:
            import socket
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("10.255.255.255", 1))
                ip = s.getsockname()[0]
                s.close()
            except Exception:
                ip = "IP-de-este-equipo"
            print(f"  Desde otros dispositivos de tu red: http://{ip}:{CONFIG['puerto']}")
        if not CONFIG["llave"]:
            print("  AVISO: no hay VERIF_LLAVE. Bien para la red de casa, pero ponla antes de abrirlo a internet.")
        print()
    if os.environ.get("ANTHROPIC_API_KEY"):
        print("  AVISO: tienes ANTHROPIC_API_KEY definida. El programa la ignora al llamar a Claude Code,\n"
              "  pero revísalo si usas Claude Code fuera de aquí.\n")
    if not os.environ.get("VERIF_NO_NAVEGADOR"):
        threading.Timer(1.5, lambda: webbrowser.open(direccion)).start()
    app.run(host=CONFIG["host"], port=CONFIG["puerto"], threaded=True, debug=False)

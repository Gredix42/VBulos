FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg curl ca-certificates bash \
 && rm -rf /var/lib/apt/lists/*

# Claude Code (instalador oficial). Cada usuario inicia sesión con su propia cuenta tras instalar.
RUN curl -fsSL https://claude.ai/install.sh | bash
ENV PATH="/root/.local/bin:${PATH}"

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py index.html ./

# Todo lo persistente (análisis, modelo de Whisper y sesión de Claude) va en /datos
ENV VERIF_HOST=0.0.0.0 \
    VERIF_NO_NAVEGADOR=1 \
    VERIF_DATOS=/datos/trabajos \
    HF_HOME=/datos/modelos \
    CLAUDE_CONFIG_DIR=/datos/claude \
    PYTHONUNBUFFERED=1

EXPOSE 8765
CMD ["python", "app.py"]

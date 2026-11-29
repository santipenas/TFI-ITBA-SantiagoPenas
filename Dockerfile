# ==============================================================================
# Dockerfile Reproducible para el Sistema de Agente Financiero (ITBA C3/C14)
# ==============================================================================
FROM python:3.12-slim

# Instalar dependencias mínimas del sistema (curl para healthcheck, build-essential para extensiones nativas)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Instalar uv desde la imagen oficial
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /app

# 1. Copiar archivos de manifiesto e instalar dependencias externas (capa cacheable)
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# 2. Copiar README, código fuente (incluyendo src/skills/*/SKILL.md) y documentación
COPY README.md ./
COPY src/ ./src/
COPY Docs/ ./Docs/
RUN mkdir -p /app/data

# 3. Instalar el paquete local del proyecto usando las dependencias ya cacheadas
RUN uv sync --frozen --no-dev

# Exponer el puerto estándar de Streamlit
EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl --fail http://localhost:8501/_stcore/health || exit 1

# Ejecutar Streamlit sin resincronizar dependencias en runtime
ENTRYPOINT ["uv", "run", "--no-sync", "streamlit", "run", "src/ui/app.py", "--server.port=8501", "--server.address=0.0.0.0"]

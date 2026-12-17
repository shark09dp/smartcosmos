# Imagem da API e dos workers (mesma imagem nas Fases 1 e 2; a imagem científica dos workers chega na Fase 3).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONUTF8=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=America/Sao_Paulo

RUN apt-get update && apt-get install -y --no-install-recommends tzdata ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

# Efemérides do JPL (DE421, ~17 MB) dentro da imagem: a API e os workers calculam sem baixar nada ao subir.
ENV EPHEMERIS_DIR=/app/data/ephemeris
RUN python -c "from skyfield.api import Loader; Loader('/app/data/ephemeris', verbose=False)('de421.bsp')"

COPY alembic.ini ./
COPY migrations ./migrations
COPY src ./src
COPY scripts ./scripts

# Usuário sem privilégios; arquivos de usuário só no volume /data/storage.
RUN useradd --system --uid 10001 --no-create-home --home-dir /app app \
    && mkdir -p /data/storage && chown -R app /app /data/storage
USER app

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=5 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=4).status == 200 else 1)"

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers"]

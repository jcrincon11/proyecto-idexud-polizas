# Backend IDEXUD — imagen de producción
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /code

# psycopg2-binary y asyncpg traen ruedas precompiladas: no hace falta gcc.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
COPY docker/entrypoint.sh /entrypoint.sh

# Usuario sin privilegios; uploads es el único directorio con escritura.
RUN useradd --create-home --uid 10001 idexud \
    && mkdir -p /code/uploads \
    && chown -R idexud:idexud /code/uploads \
    && chmod +x /entrypoint.sh
USER idexud

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"

ENTRYPOINT ["/entrypoint.sh"]

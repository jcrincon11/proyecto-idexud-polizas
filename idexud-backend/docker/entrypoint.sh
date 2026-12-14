#!/bin/sh
# Aplica las migraciones pendientes y arranca la API.
# (Antes se usaba create_all + "alembic stamp head", que marcaba como
#  aplicadas migraciones que nunca corrieron.)
set -e
alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips="*"

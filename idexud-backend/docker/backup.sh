#!/bin/sh
# Copia de seguridad diaria de la base (pg_dump formato custom).
# Conserva los últimos BACKUP_DIAS días. Restaurar:
#   docker compose exec -T postgres pg_restore -U $POSTGRES_USER -d $POSTGRES_DB --clean < archivo.dump
set -e
DIAS="${BACKUP_DIAS:-14}"
while true; do
  archivo="/backups/idexud-$(date +%Y%m%d-%H%M).dump"
  if pg_dump -h postgres -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "$archivo"; then
    echo "$(date -Iseconds) backup OK: $archivo ($(du -h "$archivo" | cut -f1))"
  else
    echo "$(date -Iseconds) ERROR en el backup" >&2
    rm -f "$archivo"
  fi
  find /backups -name 'idexud-*.dump' -mtime +"$DIAS" -delete
  sleep 86400
done

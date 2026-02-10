#!/bin/bash

BACKUP_DIR="/data/backup/postgres"
DATE=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILE="${BACKUP_DIR}/full_backup_${DATE}.sql.gz"

mkdir -p "$BACKUP_DIR"

pg_dumpall -U postgres | gzip > "$BACKUP_FILE"

find "$BACKUP_DIR" -type f -name "full_backup_*.sql.gz" -mtime +10 -exec rm -f {} \;


#!/bin/bash

# 설정
BACKUP_DIR="/data/backup/postgres"
DATE=$(date +\%Y-\%m-\%d_\%H-\%M-\%S)
FILENAME="pg_backup_$DATE.sql"
RETENTION_DAYS=15

# 백업 실행
sudo -u postgres pg_dumpall > "$BACKUP_DIR/$FILENAME"

# 오래된 백업 삭제
find "$BACKUP_DIR" -type f -name "*.sql" -mtime +$RETENTION_DAYS -exec rm -f {} \;


#!/bin/bash

# 기본 경로 설정
DEFAULT_SRC="/data/conting"
DEFAULT_DEST="/data/conting"

read -p "원본 서버 IP: " SERVER_IP
read -p "원본 서버 사용자 ID: " SERVER_USER
read -p "원본 경로 [$DEFAULT_SRC]: " SRC
read -p "복사 대상 경로 [$DEFAULT_DEST]: " DEST

# 입력 안 했을 경우 기본값 사용
SRC=${SRC:-$DEFAULT_SRC}
DEST=${DEST:-$DEFAULT_DEST}

# 대상 디렉토리 생성
sudo mkdir -p "$DEST"

echo "📂 복사 시작: $SERVER_USER@$SERVER_IP:$SRC → $DEST"
sudo rsync -avh --progress -e ssh "$SERVER_USER@$SERVER_IP:$SRC/" "$DEST/"

echo "✅ 복사 완료: $SRC → $DEST"

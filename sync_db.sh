#!/bin/bash

# 변수 초기화
DUMP_FILE="/tmp/openwebui_dump.dump"
CREATE_DUMP=true
DB_SYNC_METHOD=2  # 기본값은 기존 테이블만 삭제 후 재생성

# 원본 DB 정보 - 사용자 입력으로 변경
echo "=== 원본 DB 정보 입력 ==="
read -p "원본 DB 호스트 [49.247.14.153]: " input_src_host
SRC_HOST=${input_src_host:-"49.247.14.153"}

read -p "원본 DB 포트 [5432]: " input_src_port
SRC_PORT=${input_src_port:-"5432"}

read -p "원본 DB 이름 [conting_ai]: " input_src_db
SRC_DB=${input_src_db:-"conting_ai"}

read -p "원본 DB 사용자 ID [conting_ai]: " input_src_user
SRC_USER=${input_src_user:-"conting_ai"}

# 대상 DB 정보 - 사용자 입력으로 변경
echo ""
echo "=== 대상 DB 정보 입력 ==="
read -p "대상 DB 호스트 [localhost]: " input_dest_host
DEST_HOST=${input_dest_host:-"localhost"}

read -p "대상 DB 포트 [5432]: " input_dest_port
DEST_PORT=${input_dest_port:-"5432"}

read -p "대상 DB 이름 [conting_ai_dev]: " input_dest_db
DEST_DB=${input_dest_db:-"conting_ai_dev"}

read -p "대상 DB 사용자 ID [conting_ai_dev]: " input_dest_user
DEST_USER=${input_dest_user:-"conting_ai_dev"}

# 제외할 테이블 목록
EXCLUDE_TABLES=(
  "city_company_info"
  "city_company_info_20250204"
  "master_company_info"
  "master_company_info_20250205"
  "rb_company_ext"
  "rb_master_company"
)

# 사용자에게 모든 테이블 이전 여부 확인
read -p "모든 테이블을 이전하시겠습니까? (y/N): " migrate_all
if [[ "$migrate_all" == "y" || "$migrate_all" == "Y" ]]; then
  EXCLUDE_PARAMS=""
  echo "✅ 모든 테이블을 이전합니다."
else
  echo "🚩 제외할 테이블을 선택해주세요:"
  EXCLUDE_PARAMS=""
  for table in "${EXCLUDE_TABLES[@]}"; do
    read -p "$table 테이블을 제외하시겠습니까? (Y/n): " exclude_choice
    if [[ "$exclude_choice" != "n" && "$exclude_choice" != "N" ]]; then
      EXCLUDE_PARAMS+=" --exclude-table=${table}"
      echo "  ✓ $table 테이블 제외"
    else
      echo "  ✗ $table 테이블 포함"
    fi
  done
fi

# 동기화 방법 선택
echo ""
echo "=== 동기화 방법 선택 ==="
echo "1) 데이터베이스 전체 삭제 후 재생성"
echo "2) 기존 테이블만 삭제 후 재생성"
read -p "선택 (1-2) [2]: " sync_option
DB_SYNC_METHOD=${sync_option:-"2"}
case $DB_SYNC_METHOD in
  1)
    echo "✅ 데이터베이스 전체 삭제 후 재생성 방식을 선택했습니다."
    ;;
  2)
    echo "✅ 기존 테이블만 삭제 후 재생성 방식을 선택했습니다."
    ;;
  *)
    echo "❌ 잘못된 선택입니다. 기본 옵션(2)으로 진행합니다."
    DB_SYNC_METHOD=2
    ;;
esac

# 기존 덤프 파일 존재 여부 확인
if [ -f "$DUMP_FILE" ]; then
  read -p "⚠️ 기존 덤프 파일이 존재합니다. 새로 생성하시겠습니까? (y/N): " choice
  if [[ "$choice" == "y" || "$choice" == "Y" ]]; then
    CREATE_DUMP=true
  else
    CREATE_DUMP=false
  fi
else
  CREATE_DUMP=true
fi

# 비밀번호 입력 및 검증 함수
check_db_connection() {
  local HOST=$1
  local PORT=$2
  local USER=$3
  local PASSWORD=$4
  local DB=$5

  PGPASSWORD=$PASSWORD psql -h $HOST -p $PORT -U $USER -d $DB -c '\q' &>/dev/null
  return $?
}

# 원본 DB 비밀번호 입력
while true; do
  read -sp "🔑 원본 DB 비밀번호 입력: " SRC_PASSWORD
  echo ""
  check_db_connection $SRC_HOST $SRC_PORT $SRC_USER $SRC_PASSWORD $SRC_DB
  if [ $? -eq 0 ]; then
    echo "✅ 원본 DB 비밀번호가 확인되었습니다."
    break
  else
    echo "❌ 원본 DB 비밀번호가 잘못되었습니다. 다시 입력해주세요."
  fi
done

# 대상 DB 비밀번호 입력
while true; do
  read -sp "🔑 대상 DB 비밀번호 입력: " DEST_PASSWORD
  echo ""
  check_db_connection $DEST_HOST $DEST_PORT $DEST_USER $DEST_PASSWORD "postgres"
  if [ $? -eq 0 ]; then
    echo "✅ 대상 DB 비밀번호가 확인되었습니다."
    break
  else
    echo "❌ 대상 DB 비밀번호가 잘못되었습니다. 다시 입력해주세요."
  fi
done

echo ""
echo "=== 모든 설정이 완료되었습니다. 동기화 작업을 시작합니다. ==="
echo ""

# 덤프 파일 생성
if [ "$CREATE_DUMP" = true ]; then
  echo "🔹 원본 DB에서 덤프 생성 중..."
  PGPASSWORD=$SRC_PASSWORD pg_dump -Fc -h $SRC_HOST -p $SRC_PORT -U $SRC_USER $EXCLUDE_PARAMS $SRC_DB > $DUMP_FILE

  if [ $? -ne 0 ]; then
    echo "❌ 원본 DB에서 덤프 생성 중 오류 발생!"
    exit 1
  fi

  echo "✅ 덤프 생성 완료"
else
  echo "🔄 기존 덤프 파일을 사용합니다."
fi

# 대상 DB 확인 및 처리
echo "🔹 기존 대상 DB 확인 중..."

# 대상 DB가 존재하는지 확인
PGPASSWORD=$DEST_PASSWORD psql -h $DEST_HOST -p $DEST_PORT -U $DEST_USER -d postgres -c "SELECT 1 FROM pg_database WHERE datname='$DEST_DB'" | grep -q 1
DB_EXISTS=$?

if [ $DB_EXISTS -eq 0 ]; then
  echo "🔹 데이터베이스 '$DEST_DB'가 이미 존재합니다."
  
  # 선택한 동기화 방법에 따라 처리
  case $DB_SYNC_METHOD in
    1)
      echo "🔹 기존 대상 DB 삭제 중..."
      PGPASSWORD=$DEST_PASSWORD dropdb -h $DEST_HOST -p $DEST_PORT -U $DEST_USER $DEST_DB
      if [ $? -ne 0 ]; then
        echo "❌ 대상 DB 삭제 중 오류 발생!"
        exit 1
      fi
      
      echo "🔹 대상 DB 생성 중..."
      PGPASSWORD=$DEST_PASSWORD createdb -h $DEST_HOST -p $DEST_PORT -U $DEST_USER $DEST_DB
      if [ $? -ne 0 ]; then
        echo "❌ 대상 DB 생성 중 오류 발생!"
        exit 1
      fi
      ;;
    2)
      # 덤프 파일에서 테이블 목록 추출
      echo "🔹 덤프 파일에서 테이블 목록 추출 중..."
      TABLE_LIST=$(PGPASSWORD=$SRC_PASSWORD pg_restore -l $DUMP_FILE | grep TABLE | grep -v "TABLE DATA" | awk '{print $3}')
      
      if [ -z "$TABLE_LIST" ]; then
        echo "⚠️ 덤프 파일에서 테이블을 찾을 수 없습니다."
      else
        echo "🔹 기존 테이블 삭제 중..."
        for table in $TABLE_LIST; do
          echo "   - $table 테이블 삭제 중..."
          PGPASSWORD=$DEST_PASSWORD psql -h $DEST_HOST -p $DEST_PORT -U $DEST_USER -d $DEST_DB -c "DROP TABLE IF EXISTS $table CASCADE;" &>/dev/null
        done
        echo "✅ 기존 테이블 삭제 완료"
      fi
      ;;
  esac
else
  echo "🔹 대상 DB 생성 중..."
  PGPASSWORD=$DEST_PASSWORD createdb -h $DEST_HOST -p $DEST_PORT -U $DEST_USER $DEST_DB
  if [ $? -ne 0 ]; then
    echo "❌ 대상 DB 생성 중 오류 발생!"
    exit 1
  fi
fi

# 대상 DB 복원
echo "🔹 대상 DB에 복원 중..."
PGPASSWORD=$DEST_PASSWORD pg_restore -h $DEST_HOST -p $DEST_PORT -U $DEST_USER -d $DEST_DB -v --no-owner --no-privileges --no-comments --clean --if-exists $DUMP_FILE

if [ $? -ne 0 ]; then
  echo "⚠️ DB 복원 중 일부 오류가 발생했습니다. 하지만 일부 오류는 정상적일 수 있습니다."
else
  echo "✅ DB 복원 완료"
fi

# 임시 덤프파일 삭제
rm -f $DUMP_FILE

# 완료 메시지
echo "🎉 동기화 작업 완료!"


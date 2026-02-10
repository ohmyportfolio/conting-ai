# Conting AI

**데이터와 AI로 리드 발굴부터 미팅 준비, 제안서/견적, CRM 업데이트까지 자동화하는 하이브리드 세일즈 인텔리전스 플랫폼**

## 소개

Conting AI는 영업인을 위한 AI 세일즈 파트너입니다. 200만+ 기업 DB와 AI 기술을 결합하여 영업의 전 과정을 자동화하고, 영업팀이 고객과의 관계에만 집중할 수 있도록 지원합니다.

### 주요 기능

- **기업 검색 / 지도** - 200만+ 기업 DB 검색 및 지도 기반 타겟팅
- **AI 챗봇 / 역할 봇** - CEO/CTO 응대 시뮬레이션, 맞춤형 AI 어시스턴트
- **방문 경로 최적화** - 거리/시간 기반 자동 방문 순서 계획
- **문서 드라이브** - 제안서/계약서 파일 관리 및 팀 공유
- **문서 뷰어** - 오피스 문서, 한글(HWP) 파일 지원
- **문서 지능 분석 (RAG)** - 업로드 문서에 대한 AI 기반 질의응답 및 핵심 정보 추출
- **고객 관리** - 관심 기업 저장, 폴더 구성, 영업 진행 상태 추적
- **실시간 기업 데이터** - 공공데이터 연계 재무/경영 정보

## Tech Stack

| 영역 | 기술 |
|------|------|
| Frontend | Svelte, SvelteKit, Tailwind CSS, TypeScript |
| Backend | Python, FastAPI, Uvicorn |
| Database | PostgreSQL, MongoDB, Redis |
| AI/ML | OpenAI, Anthropic, LangChain, Sentence-Transformers |
| RAG | ChromaDB, Milvus, Qdrant |
| Infra | Docker, Kubernetes, Nginx |

## 프로젝트 셋업

### 사전 요구사항

- Node.js 18.13+ (22.x 이하)
- Python 3.11 ~ 3.12
- Docker (선택, 컨테이너 배포 시)

### 로컬 개발 환경

```bash
# 1. 저장소 클론
git clone <repository-url>
cd conting-ai

# 2. 프론트엔드 의존성 설치
npm install

# 3. 백엔드 의존성 설치
pip install uv
uv pip install -r backend/requirements.txt

# 4. 환경 변수 설정
cp .env.example .env
# .env 파일을 편집하여 필요한 값 입력

# 5. 개발 서버 실행
npm run dev
```

### Docker 실행

```bash
# Docker Compose로 실행
docker-compose up

# 또는 직접 빌드
docker build -t conting-ai .
docker run -d -p 3000:8080 \
  -v conting-ai:/app/backend/data \
  --name conting-ai \
  conting-ai
```

### 주요 스크립트

```bash
npm run dev        # 개발 서버 (프론트엔드 + 백엔드)
npm run build      # 프로덕션 빌드
npm run check      # TypeScript / Svelte 타입 체크
npm run lint       # 코드 린트
npm run format     # 코드 포맷팅
```

## 환경 변수

`.env.example` 파일을 참고하여 `.env` 파일을 설정합니다.

| 변수 | 설명 |
|------|------|
| `OPENAI_API_KEY` | OpenAI API 키 |
| `OPENAI_API_BASE_URL` | OpenAI 호환 API URL |
| `OLLAMA_BASE_URL` | Ollama 서버 URL |
| `WEBUI_SECRET_KEY` | 인증용 시크릿 키 |

## License

Copyright (c) 2024-2026 GizAI. All rights reserved.

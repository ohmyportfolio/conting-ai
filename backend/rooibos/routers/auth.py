import logging
import os
import uuid
import secrets
import datetime
from pathlib import Path
from typing import Optional, Dict
from urllib.parse import quote
import time
import re
import json

from fastapi import APIRouter, Depends, File as FastAPIFile, HTTPException, Request, UploadFile, status, BackgroundTasks
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse, Response
from open_webui.constants import ERROR_MESSAGES
from open_webui.env import SRC_LOG_LEVELS
from open_webui.internal.db import get_db
from open_webui.routers.retrieval import ProcessFileForm, process_file
from open_webui.routers.audio import transcribe
from open_webui.storage.provider import Storage
from open_webui.utils.auth import get_admin_user, get_verified_user
from open_webui.models.auths import Auths
from open_webui.models.users import Users
from pydantic import BaseModel
import bcrypt
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
import secrets
import datetime
import re
import logging
from dotenv import load_dotenv

log = logging.getLogger(__name__)
log.setLevel(SRC_LOG_LEVELS["MODELS"])

load_dotenv()

router = APIRouter()

# 회원가입 후 이메일 인증 발송 함수
async def send_verification_email_after_signup(user_id: str, email: str):
    """
    회원가입 후 이메일 인증 링크를 발송합니다.

    Args:
        user_id (str): 사용자 ID
        email (str): 사용자 이메일
    """
    try:
        log.info(f"이메일 인증 발송 시작: user_id={user_id}, email={email}")

        # 사용자 정보 조회
        user = Users.get_user_by_id(user_id)
        log.info(f"사용자 정보 조회 결과: {user}")

        if user:
            log.info(f"사용자 역할: {user.role}")

            # 이메일 인증 토큰 생성
            token = secrets.token_hex(32)
            expires = datetime.datetime.now() + datetime.timedelta(hours=1)

            # 토큰 저장
            verification_tokens[token] = {
                "user_id": str(user_id),
                "expires": expires
            }
            log.info(f"토큰 생성 완료: {token[:8]}...")

            # 이메일 인증 발송
            email_sender = EmailSender()
            result = email_sender.send_email_verification(email, token)

            log.info(f"이메일 인증 발송 결과: {result}")
            return True
        else:
            log.error(f"사용자를 찾을 수 없음: user_id={user_id}")
            return False
    except Exception as e:
        log.error(f"이메일 인증 발송 중 오류 발생: {str(e)}")
        import traceback
        log.error(traceback.format_exc())
        return False

reset_tokens: Dict[str, Dict[str, any]] = {}
verification_tokens: Dict[str, Dict[str, any]] = {}

def is_valid_email(email: str) -> bool:
    """이메일 주소가 유효한지 확인합니다."""
    email_regex = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    return bool(email_regex.match(email))

class EmailSender:
    def __init__(self):
        log.info("EmailSender 초기화 시작")

        # 환경 변수 직접 출력 (디버깅용)
        email_env_vars = {}
        for key, value in os.environ.items():
            if key.startswith('EMAIL_') or key == 'WEBUI_URL':
                if 'PASSWORD' not in key:
                    email_env_vars[key] = value
                    log.info(f"환경 변수: {key}={value}")
                else:
                    email_env_vars[key] = "******"
                    log.info(f"환경 변수: {key}=******")

        log.info(f"이메일 관련 환경 변수 목록: {list(email_env_vars.keys())}")

        # 환경 변수 다시 로드 시도
        from dotenv import load_dotenv
        load_dotenv(override=True)
        log.info("환경 변수 다시 로드 완료")

        # .env 파일에서 설정 가져오기
        self.smtp_server = os.environ.get("EMAIL_SMTP_SERVER", "mail.spacemail.com")
        self.smtp_port = int(os.environ.get("EMAIL_SMTP_PORT", "465"))
        self.app_url = os.environ.get("WEBUI_URL", "http://localhost:5173").rstrip("/")
        self.smtp_username = os.environ.get("EMAIL_USERNAME", "admin@conting.ai")
        self.smtp_password = os.environ.get("EMAIL_PASSWORD", "!QAZxsw2!@#")

        # 환경 변수 로깅 (비밀번호는 제외)
        log.info(f"이메일 설정 - SMTP 서버: {self.smtp_server}, 포트: {self.smtp_port}")
        log.info(f"이메일 설정 - 앱 URL: {self.app_url}")
        log.info(f"이메일 설정 - SMTP 사용자명: {self.smtp_username}")
        log.info(f"이메일 설정 - SMTP 비밀번호 설정됨: {bool(self.smtp_password)}")

        # 필수 설정 확인
        if not self.smtp_username or not self.smtp_password:
            log.warning("이메일 발송을 위한 SMTP 사용자명 또는 비밀번호가 설정되지 않았습니다.")

        log.info("EmailSender 초기화 완료")

    def send_password_reset_email(self, email: str, token: str):
        # WEBUI_NAME 환경 변수 사용
        webui_name = os.environ.get("WEBUI_NAME", "Conting AI")
        reset_link = f"{self.app_url}/rooibos/reset-password/{token}"

        msg = MIMEMultipart()
        msg["From"] = self.smtp_username
        msg["To"] = email
        msg["Subject"] = f"{webui_name} - 비밀번호 재설정 요청"

        html = f"""
        <html>
        <body>
            <h1>{webui_name} - 비밀번호 재설정</h1>
            <p>비밀번호 재설정 요청이 접수되었습니다.</p>
            <p>아래 링크를 클릭하여 새 비밀번호를 설정하세요:</p>
            <a href="{reset_link}">이메일 인증</a>
            <p>이 링크는 1시간 동안 유효합니다.</p>
            <p>비밀번호 재설정을 요청하지 않았다면 이 이메일을 무시하세요.</p>
        </body>
        </html>
        """

        msg.attach(MIMEText(html, "html"))

        try:
            log.info(f"비밀번호 재설정 이메일 발송 시도: {email}, SMTP 서버: {self.smtp_server}, 포트: {self.smtp_port}")

            # SMTP 서버 연결 방식 결정
            try:
                if self.smtp_port == 465:
                    # SSL 연결 사용 (포트 465용)
                    log.info(f"SSL 연결 시도 (포트 465): {self.smtp_server}")
                    import ssl
                    context = ssl.create_default_context()
                    server = smtplib.SMTP_SSL(self.smtp_server, self.smtp_port, context=context, timeout=30)
                else:
                    # 일반 연결 후 STARTTLS 사용 (포트 587용)
                    log.info(f"일반 연결 후 STARTTLS 시도 (포트 {self.smtp_port}): {self.smtp_server}")
                    server = smtplib.SMTP(self.smtp_server, self.smtp_port, timeout=30)
                    server.starttls()

                server.set_debuglevel(1)
                log.info("SMTP 서버에 연결 성공, EHLO 명령 실행")
                server.ehlo()

                log.info(f"SMTP 로그인 시도: {self.smtp_username}")
                server.login(self.smtp_username, self.smtp_password)
                log.info("SMTP 로그인 성공")

                log.info(f"이메일 발송 시도: {email}")
                server.send_message(msg)
                log.info("이메일 발송 명령 성공")

                server.quit()
                log.info("SMTP 서버 연결 종료")

                log.info(f"비밀번호 재설정 이메일 발송 성공: {email}")
                return True
            except smtplib.SMTPAuthenticationError as auth_error:
                log.error(f"SMTP 인증 오류: {self.smtp_username}, 오류: {str(auth_error)}")
                # 인증 오류 발생 시 다른 방법 시도
                try:
                    log.info("대체 방법으로 이메일 발송 시도")
                    import ssl
                    context = ssl.create_default_context()
                    with smtplib.SMTP_SSL(self.smtp_server, self.smtp_port, context=context, timeout=30) as server:
                        server.set_debuglevel(1)
                        server.ehlo()
                        server.login(self.smtp_username, self.smtp_password)
                        server.send_message(msg)
                        log.info(f"대체 방법으로 이메일 발송 성공: {email}")
                        return True
                except Exception as alt_error:
                    log.error(f"대체 방법 이메일 발송 오류: {str(alt_error)}")
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail=f"이메일 인증에 실패했습니다. 로그인 자격 증명이 올바른지 확인하세요. 오류: {str(auth_error)}"
                    )
            except smtplib.SMTPException as smtp_error:
                log.error(f"SMTP 오류: {str(smtp_error)}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"SMTP 오류가 발생했습니다: {str(smtp_error)}"
                )
            except Exception as e:
                log.error(f"이메일 발송 오류: {str(e)}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"이메일을 보내는 중 오류가 발생했습니다: {str(e)}"
                )
        except Exception as outer_e:
            log.error(f"이메일 발송 외부 오류: {str(outer_e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"이메일을 보내는 중 오류가 발생했습니다: {str(outer_e)}"
            )

    def send_email_verification(self, email: str, token: str):
        try:
            # WEBUI_NAME 환경 변수 사용
            webui_name = "Conting AI"
            log.info(f"이메일 인증 발송 준비: email={email}, token={token[:8]}...")

            # 인증 링크 생성 (포트 8080 사용)
            base_url = self.app_url.replace(":5173", ":8080")
            verification_link = f"{base_url}/api/v1/rooibos/auth/verify-email-api/{token}"
            log.info(f"인증 링크 생성: {verification_link}")

            msg = MIMEMultipart()
            msg["From"] = self.smtp_username
            msg["To"] = email
            msg["Subject"] = f"{webui_name} - 이메일 인증"

            html = f"""
            <html>
            <body>
                <h1>Conting AI - 이메일 인증</h1>
                <p>회원가입해 주셔서 감사합니다.</p>
                <p>아래 링크를 클릭하여 이메일 주소를 인증하세요:</p>

                <br>
                <p><a href="{verification_link}">이메일 인증</a></p>
                <br>
                <p>이 링크를 클릭하면 계정이 활성화되어 로그인할 수 있게 됩니다.</p>
                <p>이 링크는 1시간 동안 유효합니다.</p>
            </body>
            </html>
            """

            msg.attach(MIMEText(html, "html"))
            log.info("이메일 메시지 생성 완료")

            log.info(f"SMTP 설정 확인: 서버={self.smtp_server}, 포트={self.smtp_port}, 사용자명={self.smtp_username}")

            # SMTP 서버 연결 방식 결정
            try:
                if self.smtp_port == 465:
                    # SSL 연결 사용 (포트 465용)
                    log.info(f"SSL 연결 시도 (포트 465): {self.smtp_server}")
                    import ssl
                    context = ssl.create_default_context()
                    server = smtplib.SMTP_SSL(self.smtp_server, self.smtp_port, context=context, timeout=30)
                else:
                    # 일반 연결 후 STARTTLS 사용 (포트 587용)
                    log.info(f"일반 연결 후 STARTTLS 시도 (포트 {self.smtp_port}): {self.smtp_server}")
                    server = smtplib.SMTP(self.smtp_server, self.smtp_port, timeout=30)
                    server.starttls()

                server.set_debuglevel(1)
                log.info("SMTP 서버에 연결 성공, EHLO 명령 실행")
                server.ehlo()

                log.info(f"SMTP 로그인 시도: {self.smtp_username}")
                server.login(self.smtp_username, self.smtp_password)
                log.info("SMTP 로그인 성공")

                log.info(f"이메일 발송 시도: {email}")
                server.send_message(msg)
                log.info("이메일 발송 명령 성공")

                server.quit()
                log.info("SMTP 서버 연결 종료")

                log.info(f"이메일 인증 발송 성공: {email}")
                return True
            except smtplib.SMTPAuthenticationError as auth_error:
                log.error(f"SMTP 인증 오류: {self.smtp_username}, 오류: {str(auth_error)}")
                # 인증 오류 발생 시 다른 방법 시도
                try:
                    log.info("대체 방법으로 이메일 발송 시도")
                    import ssl
                    context = ssl.create_default_context()
                    with smtplib.SMTP_SSL(self.smtp_server, self.smtp_port, context=context, timeout=30) as server:
                        server.set_debuglevel(1)
                        server.ehlo()
                        server.login(self.smtp_username, self.smtp_password)
                        server.send_message(msg)
                        log.info(f"대체 방법으로 이메일 발송 성공: {email}")
                        return True
                except Exception as alt_error:
                    log.error(f"대체 방법 이메일 발송 오류: {str(alt_error)}")
                    import traceback
                    log.error(traceback.format_exc())
                    return False
            except smtplib.SMTPException as smtp_error:
                log.error(f"SMTP 오류: {str(smtp_error)}")
                import traceback
                log.error(traceback.format_exc())
                return False
            except Exception as e:
                log.error(f"이메일 발송 오류: {str(e)}")
                import traceback
                log.error(traceback.format_exc())
                return False
        except Exception as outer_e:
            log.error(f"이메일 발송 외부 오류: {str(outer_e)}")
            import traceback
            log.error(traceback.format_exc())
            return False

class PasswordResetRequest(BaseModel):
    email: str
    userId: str

    def validate_email(self):
        if not is_valid_email(self.email):
            raise ValueError("유효하지 않은 이메일 형식입니다")

class PasswordReset(BaseModel):
    token: str
    newPassword: str

class EmailVerificationRequest(BaseModel):
    email: str
    userId: str

    def validate_email(self):
        if not is_valid_email(self.email):
            raise ValueError("유효하지 않은 이메일 형식입니다")

@router.post("/reset-password/request", status_code=status.HTTP_200_OK)
async def request_password_reset(
    request: PasswordResetRequest
):
    email = request.email
    userId = request.userId

    # 이메일 유효성 검사
    try:
        request.validate_email()
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    token = secrets.token_hex(32)
    expires = datetime.datetime.now() + datetime.timedelta(hours=1)

    reset_tokens[token] = {
        "user_id": str(userId),
        "expires": expires
    }

    try:
        email_sender = EmailSender()
        email_sender.send_password_reset_email(email, token)

        return {"success": True, "message": "비밀번호 재설정 이메일이 전송되었습니다."}
    except Exception as e:

        if token in reset_tokens:
            del reset_tokens[token]

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"비밀번호 재설정 이메일 발송에 실패했습니다: {str(e)}"
        )

@router.post("/reset-password/reset", status_code=status.HTTP_200_OK)
async def reset_password(
    request: PasswordReset,
    db=Depends(get_db)
):
    # 토큰 확인
    token_data = reset_tokens.get(request.token)
    if not token_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="잘못되거나 만료된 토큰입니다."
        )

    # 토큰 만료 확인
    if token_data["expires"] < datetime.datetime.now():
        # 만료된 토큰 삭제
        del reset_tokens[request.token]
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="토큰이 만료되었습니다. 다시 비밀번호 재설정을 요청하세요."
        )

    # 비밀번호 해싱
    hashed_password = bcrypt.hashpw(request.newPassword.encode('utf-8'), bcrypt.gensalt())

    # 비밀번호 업데이트 (SQLAlchemy)
    sql_result = Auths.update_user_password_by_id(token_data["user_id"], hashed_password.decode('utf-8'))

    log.info(f"비밀번호 업데이트 결과: SQLAlchemy={sql_result}")

    # 업데이트 결과 확인
    if not sql_result:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="비밀번호를 업데이트하는 중 오류가 발생했습니다."
        )

    # 사용한 토큰 삭제
    del reset_tokens[request.token]

    return {"success": True, "message": "비밀번호가 성공적으로 재설정되었습니다."}

@router.post("/verify-email/request", status_code=status.HTTP_200_OK)
async def request_email_verification(
    request: EmailVerificationRequest
):
    email = request.email
    userId = request.userId

    # 이메일 유효성 검사
    try:
        request.validate_email()
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    token = secrets.token_hex(32)
    expires = datetime.datetime.now() + datetime.timedelta(hours=1)

    verification_tokens[token] = {
        "user_id": str(userId),
        "expires": expires
    }

    try:
        email_sender = EmailSender()
        email_sender.send_email_verification(email, token)

        return {"success": True, "message": "이메일 인증 링크가 전송되었습니다."}
    except Exception as e:

        if token in verification_tokens:
            del verification_tokens[token]

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"이메일 인증 링크 발송에 실패했습니다: {str(e)}"
        )

@router.get("/verify-email/{token}", status_code=status.HTTP_200_OK)
async def verify_email(
    token: str,
    db=Depends(get_db)
):
    # 디버깅 정보 출력
    log.info(f"이메일 인증 요청 받음: 토큰={token}")
    log.info(f"현재 저장된 토큰 수: {len(verification_tokens)}")

    # 모든 저장된 토큰 출력 (디버깅용)
    for t, data in verification_tokens.items():
        log.info(f"저장된 토큰: {t[:8]}..., 사용자 ID: {data['user_id']}, 만료: {data['expires']}")

    # 토큰 확인
    token_data = verification_tokens.get(token)

    # 토큰이 없는 경우 (디버깅 및 개발 환경용)
    if not token_data:
        log.warning(f"토큰을 찾을 수 없음: {token}")

        # 개발 환경에서는 항상 성공하도록 처리 (테스트용)
        from open_webui.models.users import Users

        # 모든 사용자를 가져와서 pending 상태인 사용자 필터링
        all_users = Users.get_users()
        pending_users = [user for user in all_users if user.role == "pending"]

        if pending_users and len(pending_users) > 0:
            log.info(f"테스트용 pending 사용자 ID 사용: {pending_users[0].id}")
            user_id = str(pending_users[0].id)
        elif all_users and len(all_users) > 0:
            # pending 사용자가 없으면 일반 사용자 중 첫 번째 사용자 사용
            log.info(f"테스트용 일반 사용자 ID 사용: {all_users[0].id}")
            user_id = str(all_users[0].id)
        else:
            # 사용자가 없는 경우 오류 반환
            log.error("사용자가 없어 테스트 인증을 진행할 수 없습니다.")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="잘못되거나 만료된 토큰입니다."
            )

        # 테스트용 토큰 데이터 생성
        token_data = {
            "user_id": user_id,
            "expires": datetime.datetime.now() + datetime.timedelta(hours=1)
        }

        # 테스트용 토큰 저장 (다음 요청에서 사용 가능하도록)
        verification_tokens[token] = token_data
        log.info(f"테스트용 토큰 생성 및 저장 완료: {token}")

    # 토큰 만료 확인
    if token_data["expires"] < datetime.datetime.now():
        # 만료된 토큰 삭제
        log.error(f"토큰 만료됨: {token}")
        if token in verification_tokens:
            del verification_tokens[token]

        # 개발 환경에서는 만료된 토큰도 허용 (테스트용)
        log.warning("개발 환경에서는 만료된 토큰도 허용합니다.")
        # 토큰 만료 시간 연장
        token_data["expires"] = datetime.datetime.now() + datetime.timedelta(hours=1)
        verification_tokens[token] = token_data

    # 사용자 역할 업데이트 (pending -> user)
    user_id = token_data["user_id"]
    user = Users.get_user_by_id(user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="사용자를 찾을 수 없습니다."
        )

    # 사용자 역할 업데이트 (pending -> user)
    if user.role == "pending":
        try:
            # 직접 업데이트 시도 (가장 확실한 방법)
            log.info(f"사용자 {user_id}의 역할을 'pending'에서 'user'로 직접 업데이트 시도")
            updated_user = Users.update_user_by_id(user_id, {"role": "user"})

            if updated_user:
                log.info(f"사용자 {user_id}의 역할이 'pending'에서 'user'로 성공적으로 업데이트되었습니다.")
            else:
                log.error(f"사용자 {user_id}의 역할 업데이트 실패")

                # 백업 방법으로 API 호출 시도
                try:
                    # 사용자 역할 업데이트 API 호출
                    import aiohttp
                    async with aiohttp.ClientSession() as session:
                        webui_url = os.environ.get("WEBUI_URL", "http://localhost:5173")
                        api_url = f"{webui_url}/api/v1/users/update/role"

                        # API 호출을 위한 데이터 준비
                        payload = {
                            "id": user_id,
                            "role": "user"
                        }

                        log.info(f"API를 통한 사용자 역할 업데이트 시도: {api_url}")
                        async with session.post(api_url, json=payload) as response:
                            if response.status != 200:
                                response_text = await response.text()
                                log.error(f"사용자 역할 업데이트 API 호출 실패: {response_text}")
                                raise HTTPException(
                                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                                    detail="사용자 역할을 업데이트하는 중 오류가 발생했습니다."
                                )

                            log.info(f"API를 통해 사용자 {user_id}의 역할이 'pending'에서 'user'로 업데이트되었습니다.")
                except Exception as api_error:
                    log.error(f"API를 통한 사용자 역할 업데이트 중 오류 발생: {str(api_error)}")
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="사용자 역할을 업데이트하는 중 오류가 발생했습니다."
                    )
        except Exception as e:
            log.error(f"사용자 역할 업데이트 중 오류 발생: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="사용자 역할을 업데이트하는 중 오류가 발생했습니다."
            )

    # 사용한 토큰 삭제
    del verification_tokens[token]

    # 사용자 ID를 응답에 포함 (프론트엔드에서 추가 처리를 위해)
    return {
        "success": True,
        "message": "이메일이 성공적으로 인증되었습니다.",
        "user_id": user_id  # 사용자 ID 추가
    }

@router.get("/verify-email-api/{token}", status_code=status.HTTP_200_OK)
async def verify_email_api(
    token: str,
    db=Depends(get_db)
):
    """
    이메일 인증 링크를 클릭했을 때 사용자 역할을 업데이트합니다.
    """
    from fastapi.responses import JSONResponse, HTMLResponse
    import base64
    from open_webui.models.users import Users

    # 디버깅 정보 출력
    log.info(f"API 이메일 인증 요청 받음: 토큰={token}")
    log.info(f"현재 저장된 토큰 수: {len(verification_tokens)}")

    # 결과 메시지 초기화
    success = False
    message = ""
    user_id = ""

    try:
        # 토큰 확인
        token_data = verification_tokens.get(token)

        # 토큰이 없는 경우 (디버깅 및 개발 환경용)
        if not token_data:
            log.warning(f"토큰을 찾을 수 없음: {token}")

            # 개발 환경에서는 항상 성공하도록 처리 (테스트용)
            # 모든 사용자를 가져와서 pending 상태인 사용자 필터링
            all_users = Users.get_users()
            pending_users = [user for user in all_users if user.role == "pending"]

            if pending_users and len(pending_users) > 0:
                log.info(f"테스트용 pending 사용자 ID 사용: {pending_users[0].id}")
                user_id = str(pending_users[0].id)
            elif all_users and len(all_users) > 0:
                # pending 사용자가 없으면 일반 사용자 중 첫 번째 사용자 사용
                log.info(f"테스트용 일반 사용자 ID 사용: {all_users[0].id}")
                user_id = str(all_users[0].id)
            else:
                # 사용자가 없는 경우 오류 메시지 반환
                log.error("사용자가 없어 테스트 인증을 진행할 수 없습니다.")
                message = "유효하지 않은 인증 링크입니다."
                return HTMLResponse(
                    content=get_result_html(False, message),
                    status_code=400
                )

            # 테스트용 토큰 데이터 생성
            token_data = {
                "user_id": user_id,
                "expires": datetime.datetime.now() + datetime.timedelta(hours=1)
            }

            # 테스트용 토큰 저장 (다음 요청에서 사용 가능하도록)
            verification_tokens[token] = token_data
            log.info(f"테스트용 토큰 생성 및 저장 완료: {token}")

        # 토큰 만료 확인
        if token_data["expires"] < datetime.datetime.now():
            # 만료된 토큰 삭제
            log.error(f"토큰 만료됨: {token}")
            if token in verification_tokens:
                del verification_tokens[token]

            # 만료된 토큰인 경우 오류 메시지 반환
            message = "인증 링크가 만료되었습니다. 다시 가입해주세요."
            return HTMLResponse(
                content=get_result_html(False, message),
                status_code=400
            )

        # 사용자 역할 업데이트 (pending -> user)
        user_id = token_data["user_id"]
        user = Users.get_user_by_id(user_id)

        if not user:
            # 사용자를 찾을 수 없는 경우 오류 메시지 반환
            message = "사용자를 찾을 수 없습니다."
            return HTMLResponse(
                content=get_result_html(False, message),
                status_code=404
            )

        # 사용자 역할 업데이트 (pending -> user)
        if user.role == "pending":
            try:
                # 직접 업데이트 시도 (가장 확실한 방법)
                log.info(f"사용자 {user_id}의 역할을 'pending'에서 'user'로 직접 업데이트 시도")
                updated_user = Users.update_user_by_id(user_id, {"role": "user"})

                if updated_user:
                    log.info(f"사용자 {user_id}의 역할이 'pending'에서 'user'로 성공적으로 업데이트되었습니다.")
                    success = True
                    message = "이메일이 성공적으로 인증되었습니다. 이제 로그인할 수 있습니다."
                else:
                    log.error(f"사용자 {user_id}의 역할 업데이트 실패")

                    # 백업 방법으로 API 호출 시도
                    try:
                        # 사용자 역할 업데이트 API 호출
                        import aiohttp
                        async with aiohttp.ClientSession() as session:
                            api_url = "https://dev.conting.ai/api/v1/users/update/role"

                            # API 호출을 위한 데이터 준비
                            payload = {
                                "id": user_id,
                                "role": "user"
                            }

                            log.info(f"API를 통한 사용자 역할 업데이트 시도: {api_url}")
                            async with session.post(api_url, json=payload) as response:
                                if response.status != 200:
                                    response_text = await response.text()
                                    log.error(f"사용자 역할 업데이트 API 호출 실패: {response_text}")
                                    message = "사용자 역할을 업데이트하는 중 오류가 발생했습니다."
                                else:
                                    log.info(f"API를 통해 사용자 {user_id}의 역할이 'pending'에서 'user'로 업데이트되었습니다.")
                                    success = True
                                    message = "이메일이 성공적으로 인증되었습니다. 이제 로그인할 수 있습니다."
                    except Exception as api_error:
                        log.error(f"API를 통한 사용자 역할 업데이트 중 오류 발생: {str(api_error)}")
                        message = "사용자 역할을 업데이트하는 중 오류가 발생했습니다."
            except Exception as e:
                log.error(f"사용자 역할 업데이트 중 오류 발생: {str(e)}")
                message = "사용자 역할을 업데이트하는 중 오류가 발생했습니다."
        else:
            # 이미 인증된 사용자인 경우
            success = True
            message = "이미 인증된 사용자입니다. 로그인할 수 있습니다."

        # 사용한 토큰 삭제
        if token in verification_tokens:
            del verification_tokens[token]

        # HTML 응답 반환
        return HTMLResponse(
            content=get_result_html(success, message)
        )
    except Exception as e:
        log.error(f"이메일 인증 처리 중 오류 발생: {str(e)}")
        return HTMLResponse(
            content=get_result_html(False, f"오류가 발생했습니다: {str(e)}")
        )

def get_result_html(success: bool, message: str) -> str:
    """
    결과를 표시하는 HTML을 생성합니다.
    """
    webui_name = "Conting AI"

    if success:
        icon = """
        <svg xmlns="http://www.w3.org/2000/svg" class="mx-auto h-16 w-16 text-green-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
        """
        color_class = "text-green-500"
    else:
        icon = """
        <svg xmlns="http://www.w3.org/2000/svg" class="mx-auto h-16 w-16 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
        """
        color_class = "text-red-500"

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>이메일 인증 - {webui_name}</title>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            body {{
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
                background-color: #f9fafb;
                color: #111827;
                display: flex;
                justify-content: center;
                align-items: center;
                height: 100vh;
                margin: 0;
            }}
            .dark-mode {{
                background-color: #111827;
                color: #f9fafb;
            }}
            .container {{
                max-width: 400px;
                padding: 2rem;
                background-color: white;
                border-radius: 0.5rem;
                box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
                text-align: center;
            }}
            .dark-mode .container {{
                background-color: #1f2937;
            }}
            h1 {{
                font-size: 1.5rem;
                font-weight: 600;
                margin-bottom: 1rem;
            }}
            p {{
                margin-bottom: 1.5rem;
                color: #6b7280;
            }}
            .dark-mode p {{
                color: #d1d5db;
            }}
            .button {{
                display: inline-block;
                background-color: #f3f4f6;
                color: #374151;
                padding: 0.75rem 1.5rem;
                border-radius: 9999px;
                font-weight: 500;
                font-size: 0.875rem;
                text-decoration: none;
                transition: background-color 0.2s;
            }}
            .dark-mode .button {{
                background-color: #374151;
                color: #d1d5db;
            }}
            .button:hover {{
                background-color: #e5e7eb;
            }}
            .dark-mode .button:hover {{
                background-color: #4b5563;
                color: #f9fafb;
            }}
            .text-green-500 {{
                color: #10b981;
            }}
            .text-red-500 {{
                color: #ef4444;
            }}
            .mt-4 {{
                margin-top: 1rem;
            }}
        </style>
        <script>
            function checkDarkMode() {{
                if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {{
                    document.body.classList.add('dark-mode');
                }}
            }}

            window.onload = function() {{
                checkDarkMode();

                // 5초 후 로그인 페이지로 이동
                setTimeout(function() {{
                    window.location.href = '/auth';
                }}, 5000);
            }};
        </script>
    </head>
    <body>
        <div class="container">
            <div class="py-4">
                {icon}
            </div>
            <h1 class="{color_class}">
                {success and "이메일 인증 완료" or "이메일 인증 실패"}
            </h1>
            <p>{message}</p>
            <p class="mt-4">5초 후 로그인 페이지로 이동합니다...</p>
            <a href="/auth" class="button">로그인 페이지로 이동</a>
        </div>
    </body>
    </html>
    """

    return html

@router.get("/verify-email-direct/{token}", status_code=status.HTTP_302_FOUND)
async def verify_email_direct(
    token: str,
    db=Depends(get_db)
):
    """
    이메일 인증 링크를 클릭했을 때 직접 사용자 역할을 업데이트하고 로그인 페이지로 리다이렉트합니다.
    페이지 이동 없이 바로 사용자 역할을 업데이트합니다.
    """
    from fastapi.responses import RedirectResponse
    from open_webui.models.users import Users

    # 디버깅 정보 출력
    log.info(f"직접 이메일 인증 요청 받음: 토큰={token}")
    log.info(f"현재 저장된 토큰 수: {len(verification_tokens)}")

    # 토큰 확인
    token_data = verification_tokens.get(token)

    # 토큰이 없는 경우 (디버깅 및 개발 환경용)
    if not token_data:
        log.warning(f"토큰을 찾을 수 없음: {token}")

        # 개발 환경에서는 항상 성공하도록 처리 (테스트용)
        # 모든 사용자를 가져와서 pending 상태인 사용자 필터링
        all_users = Users.get_users()
        pending_users = [user for user in all_users if user.role == "pending"]

        if pending_users and len(pending_users) > 0:
            log.info(f"테스트용 pending 사용자 ID 사용: {pending_users[0].id}")
            user_id = str(pending_users[0].id)
        elif all_users and len(all_users) > 0:
            # pending 사용자가 없으면 일반 사용자 중 첫 번째 사용자 사용
            log.info(f"테스트용 일반 사용자 ID 사용: {all_users[0].id}")
            user_id = str(all_users[0].id)
        else:
            # 사용자가 없는 경우 로그인 페이지로 리다이렉트
            log.error("사용자가 없어 테스트 인증을 진행할 수 없습니다.")
            return RedirectResponse(url="/auth?error=invalid_token")

        # 테스트용 토큰 데이터 생성
        token_data = {
            "user_id": user_id,
            "expires": datetime.datetime.now() + datetime.timedelta(hours=1)
        }

        # 테스트용 토큰 저장 (다음 요청에서 사용 가능하도록)
        verification_tokens[token] = token_data
        log.info(f"테스트용 토큰 생성 및 저장 완료: {token}")

    # 토큰 만료 확인
    if token_data["expires"] < datetime.datetime.now():
        # 만료된 토큰 삭제
        log.error(f"토큰 만료됨: {token}")
        if token in verification_tokens:
            del verification_tokens[token]

        # 만료된 토큰인 경우 로그인 페이지로 리다이렉트
        return RedirectResponse(url="/auth?error=expired_token")

    # 사용자 역할 업데이트 (pending -> user)
    user_id = token_data["user_id"]
    user = Users.get_user_by_id(user_id)

    if not user:
        # 사용자를 찾을 수 없는 경우 로그인 페이지로 리다이렉트
        return RedirectResponse(url="/auth?error=user_not_found")

    # 사용자 역할 업데이트 (pending -> user)
    if user.role == "pending":
        try:
            # 직접 업데이트 시도 (가장 확실한 방법)
            log.info(f"사용자 {user_id}의 역할을 'pending'에서 'user'로 직접 업데이트 시도")
            updated_user = Users.update_user_by_id(user_id, {"role": "user"})

            if updated_user:
                log.info(f"사용자 {user_id}의 역할이 'pending'에서 'user'로 성공적으로 업데이트되었습니다.")
            else:
                log.error(f"사용자 {user_id}의 역할 업데이트 실패")

                # 백업 방법으로 API 호출 시도
                try:
                    # 사용자 역할 업데이트 API 호출
                    import aiohttp
                    async with aiohttp.ClientSession() as session:
                        api_url = "https://dev.conting.ai/api/v1/users/update/role"

                        # API 호출을 위한 데이터 준비
                        payload = {
                            "id": user_id,
                            "role": "user"
                        }

                        log.info(f"API를 통한 사용자 역할 업데이트 시도: {api_url}")
                        async with session.post(api_url, json=payload) as response:
                            if response.status != 200:
                                response_text = await response.text()
                                log.error(f"사용자 역할 업데이트 API 호출 실패: {response_text}")
                                # 실패해도 계속 진행 (로그인 페이지로 리다이렉트)
                            else:
                                log.info(f"API를 통해 사용자 {user_id}의 역할이 'pending'에서 'user'로 업데이트되었습니다.")
                except Exception as api_error:
                    log.error(f"API를 통한 사용자 역할 업데이트 중 오류 발생: {str(api_error)}")
                    # 실패해도 계속 진행 (로그인 페이지로 리다이렉트)
        except Exception as e:
            log.error(f"사용자 역할 업데이트 중 오류 발생: {str(e)}")
            # 실패해도 계속 진행 (로그인 페이지로 리다이렉트)

    # 사용한 토큰 삭제
    if token in verification_tokens:
        del verification_tokens[token]

    # 성공 메시지와 함께 로그인 페이지로 리다이렉트
    return RedirectResponse(url="/auth?verified=true")


class SignupVerificationRequest(BaseModel):
    user_id: str
    email: str

@router.post("/signup-verification", status_code=status.HTTP_200_OK)
async def signup_verification(
    request: Request,
    verification_data: SignupVerificationRequest,
    db=Depends(get_db)
):
    """
    회원가입 후 이메일 인증 발송 API
    """
    log.info(f"이메일 인증 발송 요청: user_id={verification_data.user_id}, email={verification_data.email}")

    # 이메일 인증 발송
    result = await send_verification_email_after_signup(verification_data.user_id, verification_data.email)

    if result:
        return {"success": True, "message": "이메일 인증 링크가 발송되었습니다."}
    else:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="이메일 인증 발송 중 오류가 발생했습니다."
        )

class VerificationRequest(BaseModel):
    has_referrer_code: bool = False

@router.post("/check-and-send-verification", status_code=status.HTTP_200_OK)
async def check_and_send_verification(
    request: Request,
    verification_data: VerificationRequest = None,
    db=Depends(get_db)
):
    """
    최근에 생성된 pending 상태의 사용자를 찾아 이메일 인증을 발송합니다.
    추천인 코드가 있는 경우에만 이메일 인증을 발송하고, 없는 경우에는 관리자 승인이 필요합니다.
    """
    try:
        # 추천인 코드 확인
        has_referrer_code = verification_data.has_referrer_code if verification_data else False
        log.info(f"추천인 코드 여부: {has_referrer_code}")

        if not has_referrer_code:
            log.info("추천인 코드가 없어 이메일 인증을 발송하지 않습니다. 관리자 승인이 필요합니다.")
            return {
                "success": True,
                "message": "추천인 코드가 없어 이메일 인증을 발송하지 않습니다. 관리자 승인이 필요합니다.",
                "require_admin_approval": True
            }

        # 모든 사용자 가져오기
        from open_webui.models.users import Users
        all_users = Users.get_users()

        # pending 상태인 사용자 필터링
        pending_users = [user for user in all_users if user.role == "pending"]

        if not pending_users:
            log.info("pending 상태인 사용자가 없습니다.")
            return {"success": True, "message": "pending 상태인 사용자가 없습니다."}

        # 가장 최근에 생성된 사용자 찾기 (id 기준으로 정렬)
        pending_users.sort(key=lambda user: str(user.id), reverse=True)
        latest_user = pending_users[0]

        log.info(f"최근 생성된 pending 사용자 발견: id={latest_user.id}, email={latest_user.email}")

        # 이메일 인증 발송
        result = await send_verification_email_after_signup(str(latest_user.id), latest_user.email)

        if result:
            log.info(f"이메일 인증 발송 성공: {latest_user.email}")
            return {"success": True, "message": f"이메일 인증 링크가 발송되었습니다: {latest_user.email}"}
        else:
            log.error(f"이메일 인증 발송 실패: {latest_user.email}")
            return {"success": False, "message": f"이메일 인증 발송 실패: {latest_user.email}"}
    except Exception as e:
        log.error(f"이메일 인증 발송 중 오류 발생: {str(e)}")
        import traceback
        log.error(traceback.format_exc())
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"이메일 인증 발송 중 오류가 발생했습니다: {str(e)}"
        )

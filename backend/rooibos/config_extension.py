from open_webui.config import PersistentConfig
import os

####################################
# Extended configurations
####################################

NAVER_MAP_API_KEY = PersistentConfig(
    "NAVER_MAP_API_KEY", "naver.map.api_key", os.environ.get("NAVER_MAP_API_KEY", "")
)

NAVER_ID = PersistentConfig("NAVER_ID", "naver.id", os.environ.get("NAVER_ID", ""))

NAVER_CLIENT_SECRET = PersistentConfig(
    "NAVER.CLIENT_SECRET",
    "naver.client_secret",
    os.environ.get("NAVER_CLIENT_SECRET", ""),
)

NAVER_MAP_CLIENT_ID = PersistentConfig(
    "NAVER_MAP_CLIENT_ID",
    "naver.map.client_id",
    os.environ.get("NAVER_MAP_CLIENT_ID", ""),
)

NAVER_MAP_CLIENT_SECRET = PersistentConfig(
    "NAVER_MAP_CLIENT_SECRET",
    "naver.map.client_secret",
    os.environ.get("NAVER_MAP_CLIENT_SECRET", ""),
)

# 이메일 인증 관련 설정
EMAIL_SMTP_SERVER = PersistentConfig(
    "EMAIL_SMTP_SERVER",
    "email.smtp.server",
    os.environ.get("EMAIL_SMTP_SERVER", "smtp.gmail.com"),
)

EMAIL_SMTP_PORT = PersistentConfig(
    "EMAIL_SMTP_PORT", "email.smtp.port", os.environ.get("EMAIL_SMTP_PORT", "587")
)

EMAIL_USERNAME = PersistentConfig(
    "EMAIL_USERNAME", "email.username", os.environ.get("EMAIL_USERNAME", "")
)

EMAIL_PASSWORD = PersistentConfig(
    "EMAIL_PASSWORD", "email.password", os.environ.get("EMAIL_PASSWORD", "")
)

# Toss Payments 관련 설정
TOSS_SECRET_KEY = PersistentConfig(
    "VITE_TOSS_SECRET_KEY",
    "payments.vite.toss.secret_key",
    os.environ.get("VITE_TOSS_SECRET_KEY", ""),
)

TOSS_CLIENT_KEY = PersistentConfig(
    "VITE_TOSS_CLIENT_KEY",
    "payments.vite.toss.client_key",
    os.environ.get("VITE_TOSS_CLIENT_KEY", ""),
)

TOSS_SECURITY_KEY = PersistentConfig(
    "VITE_TOSS_SECURITY_KEY",
    "payments.vite.toss.security_key",
    os.environ.get("VITE_TOSS_SECURITY_KEY", ""),
)

ENABLE_CONTENT_DRIVE = PersistentConfig(
    "ENABLE_CONTENT_DRIVE",
    "rooibos.enable_content_drive",
    os.environ.get("ENABLE_CONTENT_DRIVE", "true"),
)

ENABLE_COMPANY_SEARCH = PersistentConfig(
    "ENABLE_COMPANY_SEARCH",
    "rooibos.enable_company_search",
    os.environ.get("ENABLE_COMPANY_SEARCH", "true"),
)


def init_extended_config(app):
    """Initialize extended configurations"""
    app.state.config.NAVER_MAP_API_KEY = NAVER_MAP_API_KEY
    app.state.config.NAVER_MAP_CLIENT_ID = NAVER_MAP_CLIENT_ID
    app.state.config.NAVER_MAP_CLIENT_SECRET = NAVER_MAP_CLIENT_SECRET
    app.state.config.NAVER_ID = NAVER_ID
    app.state.config.NAVER_CLIENT_SECRET = NAVER_CLIENT_SECRET

    # 이메일 관련 설정 추가
    app.state.config.EMAIL_SMTP_SERVER = EMAIL_SMTP_SERVER
    app.state.config.EMAIL_SMTP_PORT = EMAIL_SMTP_PORT
    app.state.config.EMAIL_USERNAME = EMAIL_USERNAME
    app.state.config.EMAIL_PASSWORD = EMAIL_PASSWORD

    # Toss Payments 관련 설정 추가
    app.state.config.TOSS_SECRET_KEY = TOSS_SECRET_KEY
    app.state.config.TOSS_CLIENT_KEY = TOSS_CLIENT_KEY
    app.state.config.TOSS_SECURITY_KEY = TOSS_SECURITY_KEY

    # ui 기능 관련 설정
    app.state.config.ENABLE_CONTENT_DRIVE = ENABLE_CONTENT_DRIVE
    app.state.config.ENABLE_COMPANY_SEARCH = ENABLE_COMPANY_SEARCH

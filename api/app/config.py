"""실행 환경 설정 — 접속 정보·세션·임베딩 제공자."""
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "dev-secret-change-me"


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://reader:devpassword@postgres:5432/reader"
    redis_url: str = "redis://redis:6379/0"

    jwt_secret: str = DEV_JWT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7

    max_failed_logins: int = 5
    lockout_minutes: int = 30

    cookie_name: str = "access_token"
    cookie_secure: bool = False
    cookie_samesite: str = "lax"

    cors_origins: list[str] = ["http://localhost:3000"]
    app_env: str = "development"

    # 임베딩: "local"은 키 없이 도는 해시 임베딩, "solar"는 Upstage Solar API
    embedding_provider: str = "local"
    embed_dim: int = 256
    upstage_api_key: str = ""

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False, extra="ignore")


settings = Settings()

# 운영 환경에서 개발용 시크릿이나 비보안 쿠키로 기동하지 않는다.
if settings.app_env == "production":
    if settings.jwt_secret == DEV_JWT_SECRET:
        raise RuntimeError("APP_ENV=production 에서는 JWT_SECRET 을 새로 지정해야 합니다")
    if not settings.cookie_secure:
        raise RuntimeError("APP_ENV=production 에서는 COOKIE_SECURE=true 여야 합니다")

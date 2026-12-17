from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-insecure-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    PROJECT_NAME: str = "SmartCosmos"
    ENVIRONMENT: str = "development"
    DATABASE_URL: str = "postgresql+asyncpg://cosmos:cosmos_local@localhost:5433/cosmos_db"
    REDIS_URL: str = "redis://localhost:6380/0"

    # Autenticação: acesso curto (JWT na memória do navegador) + renovação em cookie httpOnly, rotativa e de uso único.
    SECRET_KEY: str = DEV_SECRET
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    REFRESH_COOKIE_NAME: str = "sc_refresh"
    REGISTRATION_OPEN: bool = True

    # Chaves Fernet separadas por vírgula: a 1ª grava, todas leem (rotação). Sem chave, cadastrar chave de IA é recusado.
    FIELD_ENCRYPTION_KEYS: str = ""

    # docs/DECISOES.md D-001: "personal" libera componentes de uso não comercial; "commercial" os bloqueia.
    LICENSE_MODE: Literal["personal", "commercial"] = "personal"

    STORAGE_ROOT: str = "storage"
    CORS_ORIGINS: str = ""
    DB_ECHO: bool = False

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    def cors_origins(self) -> list[str]:
        custom = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        if custom:
            return custom
        return [] if self.is_production else ["http://localhost:3030", "http://127.0.0.1:3030"]

    def production_problems(self) -> list[str]:
        """O que impede subir em produção (lista vazia = ok)."""
        if not self.is_production:
            return []
        out: list[str] = []
        if self.SECRET_KEY == DEV_SECRET or len(self.SECRET_KEY) < 32:
            out.append("SECRET_KEY precisa ser um segredo próprio com pelo menos 32 caracteres.")
        if not self.FIELD_ENCRYPTION_KEYS.strip():
            out.append("FIELD_ENCRYPTION_KEYS é obrigatória em produção.")
        return out


settings = Settings()

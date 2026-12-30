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
    # Fases 3 e 4: tamanho máximo de UM arquivo enviado (RAW de 60 MP passa de 80 MB; FITS de câmera astro, de 100 MB).
    MAX_UPLOAD_MB: int = 400
    MAX_VIDEO_MB: int = 4000   # vídeo planetário (SER sem compressão passa de 1 GB)
    # Links de imagem e download assinados (o <img> do navegador não manda o token): validade em minutos.
    FILE_URL_TTL_MINUTES: int = 30
    # Modelos de IA de terceiros (GraXpert, CC BY-NC-SA): pasta fora do Git, montada só nos workers.
    MODELS_DIR: str = "../models"
    # Catálogo Gaia RGB (VizieR II/374) para plate solving e calibração de cor; primeiro o que responder.
    VIZIER_MIRRORS: list[str] = ["https://vizier.cfa.harvard.edu", "https://vizier.cds.unistra.fr"]

    # Efemérides do JPL (DE421, 1900-2053) para Sol, Lua e planetas. Baixadas no build da imagem; fora do Docker, no 1º uso.
    EPHEMERIS_DIR: str = "data/ephemeris"
    EPHEMERIS_FILE: str = "de421.bsp"
    # Previsão do tempo (MET Norway). Os termos deles pedem que o User-Agent identifique o app e um contato
    # (ex.: "SmartCosmos/0.2 voce@exemplo.com"). Sem contato, a MET pode recusar as chamadas.
    MET_USER_AGENT: str = "SmartCosmos/0.2"
    # Cidades (GeoNames, CC BY 4.0): carregadas uma vez pelo worker; busca local, sem chamadas externas por pesquisa.
    GEONAMES_BASE_URL: str = "https://download.geonames.org/export/dump"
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

"""Criptografia de segredos em repouso (chaves de API dos provedores de IA).

Fernet (AES-128-CBC + HMAC-SHA256) com MultiFernet: a 1ª chave de FIELD_ENCRYPTION_KEYS grava, todas leem (rotação).
O valor aberto nunca volta ao frontend nem vai para log ou auditoria: só os 4 últimos caracteres (`last4`).
"""
from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from .config import settings


class CryptoNotConfigured(RuntimeError):
    pass


def _cipher() -> MultiFernet:
    keys = [k.strip() for k in settings.FIELD_ENCRYPTION_KEYS.split(",") if k.strip()]
    if not keys:
        raise CryptoNotConfigured("FIELD_ENCRYPTION_KEYS não configurada: não é possível guardar segredos.")
    try:
        return MultiFernet([Fernet(k.encode()) for k in keys])
    except (ValueError, TypeError) as exc:
        raise CryptoNotConfigured("FIELD_ENCRYPTION_KEYS inválida (gere com Fernet.generate_key()).") from exc


def is_configured() -> bool:
    try:
        _cipher()
        return True
    except CryptoNotConfigured:
        return False


def encrypt(value: str) -> str:
    return _cipher().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt(token: str) -> str:
    try:
        return _cipher().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise CryptoNotConfigured("Não foi possível abrir o segredo: a chave de criptografia mudou?") from exc


def last4(value: str) -> str:
    return value[-4:] if len(value) >= 8 else "****"

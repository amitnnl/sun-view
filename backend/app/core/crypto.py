"""Symmetric Fernet encryption helpers for sensitive guest PII (ID proof numbers)."""

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings
from app.core.exceptions import AppError


def _get_fernet() -> Fernet:
    key = get_settings().PII_ENCRYPTION_KEY
    if not key:
        raise RuntimeError("PII_ENCRYPTION_KEY environment variable is not configured.")
    try:
        return Fernet(key.encode("utf-8"))
    except Exception as exc:
        raise RuntimeError(
            "PII_ENCRYPTION_KEY must be a valid 32-byte URL-safe base64 key."
        ) from exc


def encrypt_pii(plaintext: str) -> bytes:
    """Encrypt sensitive PII string into binary ciphertext."""
    return _get_fernet().encrypt(plaintext.strip().encode("utf-8"))


def decrypt_pii(ciphertext: bytes) -> str:
    """Decrypt binary ciphertext back into plaintext PII."""
    try:
        return _get_fernet().decrypt(ciphertext).decode("utf-8")
    except InvalidToken as exc:
        raise AppError(
            code="PII_DECRYPTION_FAILED",
            message="Unable to decrypt sensitive identity document.",
            status_code=500,
        ) from exc


def mask_id_last4(raw_number: str) -> str:
    """Return last 4 characters for safe masked display."""
    cleaned = raw_number.strip()
    return cleaned[-4:] if len(cleaned) >= 4 else cleaned

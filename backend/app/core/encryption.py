"""Symmetric encryption for integration tokens using Fernet (AES-128-CBC)."""
import base64
import hashlib
from cryptography.fernet import Fernet
from app.core.config import settings


def _derive_key() -> bytes:
    """Derive a Fernet-compatible 32-byte key from the app's SECRET_KEY."""
    digest = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    return base64.urlsafe_b64encode(digest)


_fernet = Fernet(_derive_key())


def encrypt_token(plaintext: str) -> str:
    """Encrypt a token string, return base64 ciphertext."""
    return _fernet.encrypt(plaintext.encode()).decode()


def decrypt_token(ciphertext: str) -> str:
    """Decrypt a base64 ciphertext back to the original token string."""
    return _fernet.decrypt(ciphertext.encode()).decode()

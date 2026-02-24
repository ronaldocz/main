import base64
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from app.config import settings


def _get_key() -> bytes:
    key_b64 = settings.ENCRYPTION_KEY
    key = base64.b64decode(key_b64)
    if len(key) not in (16, 24, 32):
        # Derive a 32-byte key from whatever was given
        import hashlib
        key = hashlib.sha256(key_b64.encode()).digest()
    return key


def encrypt(plaintext: str) -> str:
    """Encrypt a string using AES-256-GCM. Returns base64-encoded ciphertext."""
    if not plaintext:
        return plaintext
    key = _get_key()
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    ct = aesgcm.encrypt(nonce, plaintext.encode(), None)
    return base64.b64encode(nonce + ct).decode()


def decrypt(ciphertext: str) -> str:
    """Decrypt a base64-encoded AES-256-GCM ciphertext."""
    if not ciphertext:
        return ciphertext
    try:
        key = _get_key()
        aesgcm = AESGCM(key)
        data = base64.b64decode(ciphertext)
        nonce, ct = data[:12], data[12:]
        return aesgcm.decrypt(nonce, ct, None).decode()
    except Exception:
        # Return as-is if decryption fails (e.g., not encrypted yet)
        return ciphertext

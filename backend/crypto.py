from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets


def _key() -> bytes:
    secret = os.getenv("AAROGYA_DATA_KEY", "dev-data-key-change-before-production")
    return hashlib.sha256(secret.encode("utf-8")).digest()


def pseudonymize(value: str) -> str:
    digest = hmac.new(_key(), value.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"pid_{digest[:24]}"


def encrypt_text(plain_text: str) -> str:
    """Small dependency-free envelope encryption for PoC local storage.

    Production deployments should replace this with a KMS/HSM-backed AEAD mode.
    """
    nonce = secrets.token_bytes(16)
    data = plain_text.encode("utf-8")
    stream = b""
    counter = 0
    while len(stream) < len(data):
        counter += 1
        stream += hmac.new(_key(), nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
    cipher = bytes(a ^ b for a, b in zip(data, stream))
    tag = hmac.new(_key(), nonce + cipher, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + tag + cipher).decode("ascii")


def decrypt_text(token: str) -> str:
    raw = base64.urlsafe_b64decode(token.encode("ascii"))
    nonce, tag, cipher = raw[:16], raw[16:48], raw[48:]
    expected = hmac.new(_key(), nonce + cipher, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected):
        raise ValueError("Encrypted payload integrity check failed")
    stream = b""
    counter = 0
    while len(stream) < len(cipher):
        counter += 1
        stream += hmac.new(_key(), nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
    return bytes(a ^ b for a, b in zip(cipher, stream)).decode("utf-8")

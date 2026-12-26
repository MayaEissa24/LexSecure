"""
encryption.py - AES-256-GCM encryption for LexSecure.

Takes an approved legal message and a 256-bit key, and returns the three
pieces GCM produces: nonce, ciphertext, and authentication tag.
"""

import os
from dataclasses import dataclass

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from security.key_management import validate_key

NONCE_SIZE_BYTES = 12  # 96 bits, the size GCM is designed for
TAG_SIZE_BYTES = 16    # 128-bit authentication tag

# Authenticated (but not encrypted) header. Changing it breaks decryption.
ASSOCIATED_DATA = b"LXS1"


class EncryptionError(Exception):
    """Raised when a message cannot be encrypted."""


@dataclass(frozen=True)
class EncryptedMessage:
    """The three parts produced by one AES-GCM encryption."""
    nonce: bytes       # 12 bytes
    ciphertext: bytes  # same length as the plaintext
    tag: bytes         # 16 bytes


def encrypt_message(plaintext, key: bytes) -> EncryptedMessage:
    """Encrypt `plaintext` (str or bytes) with a 256-bit `key`.

    A fresh random nonce is generated for every call.
    """
    key = validate_key(key)

    if isinstance(plaintext, str):
        plaintext = plaintext.encode("utf-8")
    elif isinstance(plaintext, (bytes, bytearray)):
        plaintext = bytes(plaintext)
    else:
        raise EncryptionError("Message must be text or bytes.")

    nonce = os.urandom(NONCE_SIZE_BYTES)
    combined = AESGCM(key).encrypt(nonce, plaintext, ASSOCIATED_DATA)

    # The library returns ciphertext followed by the 16-byte tag.
    ciphertext = combined[:-TAG_SIZE_BYTES]
    tag = combined[-TAG_SIZE_BYTES:]
    return EncryptedMessage(nonce=nonce, ciphertext=ciphertext, tag=tag)
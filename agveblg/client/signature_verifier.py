import hashlib
from pathlib import Path

from cryptography.exceptions import InvalidSignature

from cryptography.hazmat.primitives import serialization

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PublicKey
)


CLIENT_DIR = Path(__file__).resolve().parent

TRUSTED_KEY_PATH = (
    CLIENT_DIR / "trusted_keys" / "public_key.pem"
)


# Guvenilir acik anahtari yukle
def load_trusted_key(file_path=TRUSTED_KEY_PATH):

    public_key = serialization.load_pem_public_key(
        Path(file_path).read_bytes()
    )

    if not isinstance(public_key, Ed25519PublicKey):
        raise TypeError("Gecersiz acik anahtar tipi.")

    return public_key


# Dijital imzayi dogrula
def verify_signature(
        metadata_bytes,
        signature_bytes,
        public_key):

    if len(signature_bytes) != 64:
        return False

    try:

        public_key.verify(
            signature_bytes,
            metadata_bytes
        )

        return True

    except InvalidSignature:

        return False


# Acik anahtarin kimligini hesapla
def get_key_fingerprint(public_key):

    raw_key = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw
    )

    return hashlib.sha256(raw_key).hexdigest()
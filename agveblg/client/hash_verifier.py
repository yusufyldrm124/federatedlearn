import hashlib
import hmac


# Modelin SHA-256 degerini hesapla
def calculate_model_hash(model_bytes):

    return hashlib.sha256(
        model_bytes
    ).hexdigest()


# Modelin butunlugunu dogrula
def verify_model_hash(
        model_bytes,
        expected_hash):

    actual_hash = calculate_model_hash(
        model_bytes
    )

    return hmac.compare_digest(
        actual_hash,
        expected_hash
    )


# Model dosyasinin boyutunu dogrula
def verify_model_size(
        model_bytes,
        expected_size):

    return (
        type(expected_size) is int
        and len(model_bytes) == expected_size
    )
import hashlib
import hmac
from pathlib import Path


# Projenin ana dizini
BASE_DIR = Path(__file__).resolve().parent.parent

# ONNX dosyalarinin bulundugu klasor
MODEL_DIR = BASE_DIR / "models"


# SHA-256 hash hesaplama fonksiyonu
def calculate_sha256(file_path):

    file_path = Path(file_path)

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Dosya bulunamadi: {file_path}"
        )

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        while True:

            data = file.read(4096)

            if not data:
                break

            sha256.update(data)

    return sha256.hexdigest()


# Dosya butunlugu dogrulama fonksiyonu
def verify_hash(file_path, expected_hash):

    actual_hash = calculate_sha256(file_path)

    return hmac.compare_digest(
        actual_hash,
        expected_hash
    )


if __name__ == "__main__":

    print("SHA-256 hash degerleri hesaplaniyor...\n")

    for version in [1, 2, 3]:

        model_path = MODEL_DIR / f"global_v{version}.onnx"

        model_hash = calculate_sha256(model_path)

        print(f"Model: global_v{version}.onnx")
        print(f"SHA-256: {model_hash}")
        print(f"Hash uzunlugu: {len(model_hash)}")
        print("-" * 75)

    print("Tum hash degerleri basariyla hesaplandi.")
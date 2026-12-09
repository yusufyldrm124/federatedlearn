import json
from pathlib import Path
from datetime import datetime, timezone, timedelta

from server.hash_generator import calculate_sha256

from server.key_generator import (
    load_public_key,
    get_key_fingerprint,
    PUBLIC_KEY_PATH
)


# Projenin ana dizini
BASE_DIR = Path(__file__).resolve().parent.parent

# Dosya klasorleri
MODEL_DIR = BASE_DIR / "models"
METADATA_DIR = BASE_DIR / "metadata"

METADATA_DIR.mkdir(parents=True, exist_ok=True)


# Metadata olusturma fonksiyonu
def create_metadata(
        version,
        federated_round,
        model_dir=MODEL_DIR,
        public_key_path=PUBLIC_KEY_PATH):

    # Surum ve tur numarasi kontrolu
    if type(version) is not int or version < 1:
        raise ValueError("Gecersiz surum numarasi.")

    if type(federated_round) is not int or federated_round < 0:
        raise ValueError("Gecersiz federated tur numarasi.")

    # ONNX dosyasinin konumu
    model_path = Path(model_dir) / f"global_v{version}.onnx"

    if not model_path.is_file():
        raise FileNotFoundError(
            f"Model bulunamadi: {model_path}"
        )

    # SHA-256 hash hesapla
    model_hash = calculate_sha256(model_path)

    # Acik anahtari yukle
    public_key = load_public_key(public_key_path)

    # Anahtar kimligini olustur
    key_id = get_key_fingerprint(public_key)

    # Model dosyasinin boyutunu hesapla
    file_size = model_path.stat().st_size

    # Olusturulma zamani
    created_at = datetime.now(timezone.utc)

    # Gecerlilik suresi: 30 gun
    expires_at = created_at + timedelta(days=30)

    # Metadata bilgilerini olustur
    metadata = {
        "model_name": "global_model",
        "version": version,
        "federated_round": federated_round,
        "format": "ONNX",
        "model_file": "model.onnx",
        "sha256": model_hash,
        "file_size": file_size,
        "hash_algorithm": "SHA-256",
        "signature_algorithm": "Ed25519",
        "key_id": key_id,
        "created_at": created_at.isoformat(),
        "expires_at": expires_at.isoformat(),
        "compatible_devices": [
            "windows",
            "linux"
        ]
    }

    return metadata


# Metadata dosyasini kaydet
def save_metadata(metadata, output_dir=METADATA_DIR):

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    version = metadata["version"]

    metadata_path = output_dir / f"metadata_v{version}.json"

    with open(metadata_path, "w", encoding="utf-8") as file:

        json.dump(
            metadata,
            file,
            indent=4,
            ensure_ascii=False,
            sort_keys=True
        )

    return metadata_path


# Ana program
if __name__ == "__main__":

    print("Metadata dosyalari olusturuluyor...\n")

    for version in [1, 2, 3]:

        metadata = create_metadata(
            version=version,
            federated_round=version * 5
        )

        metadata_path = save_metadata(metadata)

        print(f"Model surumu: v{version}")
        print(f"Federated Round: {metadata['federated_round']}")
        print(f"SHA-256: {metadata['sha256']}")
        print(f"Key ID: {metadata['key_id']}")
        print(f"Dosya boyutu: {metadata['file_size']} byte")
        print(f"Metadata konumu: {metadata_path}")

        print("-" * 75)

    print("Tum metadata dosyalari basariyla olusturuldu.")
import json
import pytest

from pathlib import Path
from datetime import datetime, timedelta

from server.metadata_generator import (
    create_metadata,
    save_metadata
)

from server.hash_generator import calculate_sha256

from server.key_generator import (
    generate_keys,
    load_public_key,
    get_key_fingerprint
)


BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models"


# Testler icin gecici anahtar olustur
@pytest.fixture
def public_key_path(tmp_path):

    private_path, public_path = generate_keys(
        tmp_path / "keys"
    )

    return public_path


# TEST 1: Farkli surumlerin metadata kontrolu
@pytest.mark.parametrize("version", [1, 2, 3])
def test_metadata_creation(version, public_key_path):

    metadata = create_metadata(
        version=version,
        federated_round=version * 5,
        public_key_path=public_key_path
    )

    assert metadata["version"] == version
    assert metadata["federated_round"] == version * 5
    assert metadata["format"] == "ONNX"
    assert metadata["model_name"] == "global_model"
    assert metadata["model_file"] == "model.onnx"
    assert metadata["signature_algorithm"] == "Ed25519"
    assert metadata["hash_algorithm"] == "SHA-256"

    print(f"v{version} metadata testi basarili.")


# TEST 2: Hash ve dosya boyutu kontrolu
def test_metadata_hash(public_key_path):

    metadata = create_metadata(
        2, 10,
        public_key_path=public_key_path
    )

    model_path = MODEL_DIR / "global_v2.onnx"

    expected_hash = calculate_sha256(model_path)

    assert metadata["sha256"] == expected_hash
    assert len(metadata["sha256"]) == 64

    assert metadata["file_size"] == model_path.stat().st_size

    print("Hash ve dosya boyutu dogru.")


# TEST 3: Zaman damgasi kontrolu
def test_metadata_dates(public_key_path):

    metadata = create_metadata(
        2, 10,
        public_key_path=public_key_path
    )

    created = datetime.fromisoformat(
        metadata["created_at"]
    )

    expires = datetime.fromisoformat(
        metadata["expires_at"]
    )

    assert created.utcoffset() == timedelta(0)
    assert expires.utcoffset() == timedelta(0)

    assert expires - created == timedelta(days=30)

    print("Zaman damgasi ve gecerlilik suresi dogru.")


# TEST 4: Anahtar kimligi kontrolu
def test_metadata_key_id(public_key_path):

    metadata = create_metadata(
        2, 10,
        public_key_path=public_key_path
    )

    public_key = load_public_key(public_key_path)

    expected_key_id = get_key_fingerprint(public_key)

    assert metadata["key_id"] == expected_key_id
    assert len(metadata["key_id"]) == 64

    print("Anahtar kimligi dogrulandi.")


# TEST 5: JSON kaydetme ve okuma kontrolu
def test_metadata_save(tmp_path, public_key_path):

    metadata = create_metadata(
        2, 10,
        public_key_path=public_key_path
    )

    metadata_path = save_metadata(
        metadata,
        output_dir=tmp_path / "metadata"
    )

    assert metadata_path.is_file()

    with open(metadata_path, "r", encoding="utf-8") as file:

        loaded_metadata = json.load(file)

    assert loaded_metadata == metadata

    print("JSON dosyasi basariyla kaydedildi ve okundu.")


# TEST 6: Gecersiz bilgilerin kontrolu
def test_invalid_metadata(public_key_path):

    with pytest.raises(ValueError):

        create_metadata(
            0, 10,
            public_key_path=public_key_path
        )

    with pytest.raises(ValueError):

        create_metadata(
            2, -5,
            public_key_path=public_key_path
        )

    print("Gecersiz surum ve tur bilgileri reddedildi.")
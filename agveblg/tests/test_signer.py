import json
import shutil
import pytest
from pathlib import Path

from server.key_generator import generate_keys

from server.metadata_generator import (
    create_metadata,
    save_metadata
)

from server.signer import (
    sign_metadata,
    verify_signature
)


BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models"


# Testler icin gecici calisma ortami olustur
@pytest.fixture
def environment(tmp_path):

    private_path, public_path = generate_keys(
        tmp_path / "keys"
    )

    model_dir = tmp_path / "models"
    metadata_dir = tmp_path / "metadata"
    signature_dir = tmp_path / "signatures"

    model_dir.mkdir()

    # Orijinal modellerin kopyalarini olustur
    for version in [1, 2, 3]:

        shutil.copyfile(
            MODEL_DIR / f"global_v{version}.onnx",
            model_dir / f"global_v{version}.onnx"
        )

    return {
        "private": private_path,
        "public": public_path,
        "models": model_dir,
        "metadata": metadata_dir,
        "signatures": signature_dir
    }


# Test metadata dosyasini olustur
def prepare_metadata(env, version=2):

    metadata = create_metadata(
        version=version,
        federated_round=version * 5,
        model_dir=env["models"],
        public_key_path=env["public"]
    )

    return save_metadata(
        metadata,
        output_dir=env["metadata"]
    )


# Test imzasini olustur
def create_signature(env, metadata_path):

    return sign_metadata(
        metadata_path,
        private_key_path=env["private"],
        model_dir=env["models"],
        output_dir=env["signatures"]
    )


# TEST 1: Gecerli imzalarin kontrolu
@pytest.mark.parametrize("version", [1, 2, 3])
def test_valid_signature(environment, version):

    env = environment

    metadata_path = prepare_metadata(env, version)

    signature_path = create_signature(env, metadata_path)

    assert signature_path.is_file()
    assert signature_path.stat().st_size == 64

    assert verify_signature(
        metadata_path,
        signature_path,
        env["public"]
    ) is True

    print(f"v{version} imzasi basariyla dogrulandi.")


# TEST 2: Degistirilmis metadata
def test_tampered_metadata(environment):

    env = environment

    metadata_path = prepare_metadata(env)

    signature_path = create_signature(env, metadata_path)

    metadata = json.loads(
        metadata_path.read_bytes()
    )

    # Surum numarasini degistir
    metadata["version"] = 99

    metadata_path.write_text(
        json.dumps(metadata, indent=4, sort_keys=True),
        encoding="utf-8"
    )

    assert verify_signature(
        metadata_path,
        signature_path,
        env["public"]
    ) is False

    print("Degistirilmis metadata reddedildi.")


# TEST 3: Degistirilmis dijital imza
def test_tampered_signature(environment):

    env = environment

    metadata_path = prepare_metadata(env)

    signature_path = create_signature(env, metadata_path)

    signature = bytearray(
        signature_path.read_bytes()
    )

    # Imzanin ilk byte'indaki bir biti degistir
    signature[0] ^= 1

    signature_path.write_bytes(signature)

    assert verify_signature(
        metadata_path,
        signature_path,
        env["public"]
    ) is False

    print("Degistirilmis dijital imza reddedildi.")


# TEST 4: Yanlis acik anahtar
def test_wrong_public_key(environment, tmp_path):

    env = environment

    metadata_path = prepare_metadata(env)

    signature_path = create_signature(env, metadata_path)

    wrong_private, wrong_public = generate_keys(
        tmp_path / "wrong_keys"
    )

    assert verify_signature(
        metadata_path,
        signature_path,
        wrong_public
    ) is False

    print("Yanlis acik anahtar reddedildi.")


# TEST 5: Yanlis anahtar kimligi
def test_wrong_key_id(environment):

    env = environment

    metadata_path = prepare_metadata(env)

    metadata = json.loads(
        metadata_path.read_bytes()
    )

    metadata["key_id"] = "0" * 64

    metadata_path.write_text(
        json.dumps(metadata),
        encoding="utf-8"
    )

    with pytest.raises(ValueError, match="Anahtar kimligi"):
        create_signature(env, metadata_path)

    print("Yanlis anahtar kimligiyle imzalama engellendi.")


# TEST 6: Degistirilmis ONNX dosyasi
def test_tampered_model(environment):

    env = environment

    metadata_path = prepare_metadata(env)

    model_path = env["models"] / "global_v2.onnx"

    # ONNX dosyasinin sonuna yeni veri ekle
    with model_path.open("ab") as file:
        file.write(b"TAMPERED_DATA")

    with pytest.raises(ValueError, match="SHA-256"):
        create_signature(env, metadata_path)

    print("Degistirilmis modelin imzalanmasi engellendi.")


# TEST 7: Eksik imza dosyasi
def test_missing_signature(environment):

    env = environment

    metadata_path = prepare_metadata(env)

    signature_path = create_signature(env, metadata_path)

    # Imza dosyasini sil
    signature_path.unlink()

    assert verify_signature(
        metadata_path,
        signature_path,
        env["public"]
    ) is False

    print("Eksik imza dosyasi reddedildi.")
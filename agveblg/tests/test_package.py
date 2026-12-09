import json
import shutil
import zipfile
import pytest

from pathlib import Path

from server.key_generator import (
    generate_keys,
    load_private_key
)

from server.metadata_generator import (
    create_metadata,
    save_metadata
)

from server.signer import sign_metadata

from server.package_builder import build_package


BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models"


# Gecici test ortami olustur
@pytest.fixture
def environment(tmp_path):

    private_path, public_path = generate_keys(
        tmp_path / "keys"
    )

    model_dir = tmp_path / "models"
    metadata_dir = tmp_path / "metadata"
    signature_dir = tmp_path / "signatures"
    package_dir = tmp_path / "packages"

    model_dir.mkdir()

    for version in [1, 2, 3]:

        # ONNX dosyasini kopyala
        shutil.copyfile(
            MODEL_DIR / f"global_v{version}.onnx",
            model_dir / f"global_v{version}.onnx"
        )

        # Metadata olustur
        metadata = create_metadata(
            version=version,
            federated_round=version * 5,
            model_dir=model_dir,
            public_key_path=public_path
        )

        metadata_path = save_metadata(
            metadata,
            output_dir=metadata_dir
        )

        # Metadata dosyasini imzala
        sign_metadata(
            metadata_path,
            private_key_path=private_path,
            model_dir=model_dir,
            output_dir=signature_dir
        )

    return {
        "private": private_path,
        "public": public_path,
        "models": model_dir,
        "metadata": metadata_dir,
        "signatures": signature_dir,
        "packages": package_dir
    }


# Test paketi olusturma
def create_test_package(env, version=2):

    return build_package(
        version=version,
        model_dir=env["models"],
        metadata_dir=env["metadata"],
        signature_dir=env["signatures"],
        output_dir=env["packages"],
        public_key_path=env["public"]
    )


# TEST 1: Gecerli paketler
@pytest.mark.parametrize("version", [1, 2, 3])
def test_valid_package(environment, version):

    env = environment

    package_path = create_test_package(
        env,
        version
    )

    assert package_path.is_file()

    with zipfile.ZipFile(package_path, "r") as package:

        # ZIP butunlugunu kontrol et
        assert package.testzip() is None

        # Yalnizca 3 dosya bulunmali
        assert sorted(package.namelist()) == [
            "metadata.json",
            "model.onnx",
            "signature.sig"
        ]

        # Dosya iceriklerini kontrol et
        assert package.read("model.onnx") == (
            env["models"] / f"global_v{version}.onnx"
        ).read_bytes()

        assert package.read("metadata.json") == (
            env["metadata"] / f"metadata_v{version}.json"
        ).read_bytes()

        assert package.read("signature.sig") == (
            env["signatures"] / f"signature_v{version}.sig"
        ).read_bytes()

        assert len(package.read("signature.sig")) == 64

    print(f"v{version} paketi basariyla olusturuldu.")


# TEST 2: Degistirilmis model
def test_tampered_model(environment):

    env = environment

    model_path = env["models"] / "global_v2.onnx"

    with model_path.open("ab") as file:
        file.write(b"TAMPERED_DATA")

    with pytest.raises(ValueError, match="SHA-256"):

        create_test_package(env)

    assert not (
        env["packages"] / "model_update_v2.zip"
    ).exists()

    print("Degistirilmis model reddedildi.")


# TEST 3: Degistirilmis metadata
def test_tampered_metadata(environment):

    env = environment

    metadata_path = (
        env["metadata"] / "metadata_v2.json"
    )

    metadata = json.loads(
        metadata_path.read_bytes()
    )

    metadata["version"] = 99

    metadata_path.write_text(
        json.dumps(metadata),
        encoding="utf-8"
    )

    with pytest.raises(ValueError, match="Dijital imza"):

        create_test_package(env)

    print("Degistirilmis metadata reddedildi.")


# TEST 4: Degistirilmis dijital imza
def test_tampered_signature(environment):

    env = environment

    signature_path = (
        env["signatures"] / "signature_v2.sig"
    )

    signature = bytearray(
        signature_path.read_bytes()
    )

    signature[0] ^= 1

    signature_path.write_bytes(signature)

    with pytest.raises(ValueError, match="Dijital imza"):

        create_test_package(env)

    print("Degistirilmis imza reddedildi.")


# TEST 5: Yanlis acik anahtar
def test_wrong_public_key(environment, tmp_path):

    env = environment

    _, wrong_public = generate_keys(
        tmp_path / "wrong_keys"
    )

    env["public"] = wrong_public

    with pytest.raises(ValueError, match="Dijital imza"):

        create_test_package(env)

    print("Yanlis acik anahtar reddedildi.")


# TEST 6: Eksik dosya
def test_missing_file(environment):

    env = environment

    signature_path = (
        env["signatures"] / "signature_v2.sig"
    )

    signature_path.unlink()

    with pytest.raises(FileNotFoundError):

        create_test_package(env)

    print("Eksik dosyali paket reddedildi.")


# TEST 7: Yanlis model surumu
def test_wrong_version(environment):

    env = environment

    # v1 metadata ve imzasini v2 adiyla kopyala
    shutil.copyfile(
        env["metadata"] / "metadata_v1.json",
        env["metadata"] / "metadata_v2.json"
    )

    shutil.copyfile(
        env["signatures"] / "signature_v1.sig",
        env["signatures"] / "signature_v2.sig"
    )

    with pytest.raises(ValueError, match="Metadata surumu"):

        create_test_package(env)

    print("Yanlis surum reddedildi.")


# TEST 8: Yanlis dosya boyutu
def test_wrong_file_size(environment):

    env = environment

    metadata_path = (
        env["metadata"] / "metadata_v2.json"
    )

    signature_path = (
        env["signatures"] / "signature_v2.sig"
    )

    metadata = json.loads(
        metadata_path.read_bytes()
    )

    metadata["file_size"] += 100

    metadata_bytes = json.dumps(
        metadata
    ).encode("utf-8")

    metadata_path.write_bytes(metadata_bytes)

    # Hatali metadata icin test imzasi olustur
    private_key = load_private_key(env["private"])

    signature_path.write_bytes(
        private_key.sign(metadata_bytes)
    )

    with pytest.raises(ValueError, match="dosya boyutu"):

        create_test_package(env)

    print("Yanlis dosya boyutu reddedildi.")


# TEST 9: Mevcut paketin korunmasi
def test_preserve_existing_package(environment):

    env = environment

    # Once gecerli paket olustur
    package_path = create_test_package(env)

    original_bytes = package_path.read_bytes()

    # Kaynak modeli boz
    model_path = env["models"] / "global_v2.onnx"

    with model_path.open("ab") as file:
        file.write(b"CORRUPTED")

    # Yeni paketleme basarisiz olmali
    with pytest.raises(ValueError):

        create_test_package(env)

    # Onceki paket degismemis olmali
    assert package_path.read_bytes() == original_bytes

    print("Mevcut gecerli paket korundu.")
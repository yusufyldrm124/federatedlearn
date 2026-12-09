import pytest
import shutil
from pathlib import Path

from server.hash_generator import (
    calculate_sha256,
    verify_hash
)


BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models"


# TEST 1: Bilinen SHA-256 degerinin kontrolu
def test_known_hash(tmp_path):

    file_path = tmp_path / "sample.txt"

    file_path.write_bytes(b"abc")

    expected_hash = (
        "ba7816bf8f01cfea414140de5dae2223"
        "b00361a396177a9cb410ff61f20015ad"
    )

    assert calculate_sha256(file_path) == expected_hash

    print("Bilinen SHA-256 testi basarili.")


# TEST 2: Orijinal ONNX dosyalarinin kontrolu
@pytest.mark.parametrize("version", [1, 2, 3])
def test_original_file(version):

    model_path = MODEL_DIR / f"global_v{version}.onnx"

    expected_hash = calculate_sha256(model_path)

    result = verify_hash(model_path, expected_hash)

    assert result is True

    print(f"Orijinal v{version} dosyasi dogrulandi.")


# TEST 3: Degistirilmis ONNX dosyasinin kontrolu
def test_tampered_file(tmp_path):

    original_path = MODEL_DIR / "global_v2.onnx"

    expected_hash = calculate_sha256(original_path)

    tampered_path = tmp_path / "tampered_model.onnx"

    # Orijinal dosyanin kopyasini olustur
    shutil.copyfile(original_path, tampered_path)

    # Dosyanin sonuna yeni byte ekle
    with open(tampered_path, "ab") as file:
        file.write(b"TAMPERED_DATA")

    actual_hash = calculate_sha256(tampered_path)

    result = verify_hash(
        tampered_path,
        expected_hash
    )

    print(f"Orijinal hash: {expected_hash}")
    print(f"Degismis hash: {actual_hash}")

    assert expected_hash != actual_hash
    assert result is False

    print("Degistirilmis dosya basariyla reddedildi.")


# TEST 4: Farkli model surumlerinin karsilastirilmasi
def test_different_versions():

    hash_v1 = calculate_sha256(
        MODEL_DIR / "global_v1.onnx"
    )

    hash_v2 = calculate_sha256(
        MODEL_DIR / "global_v2.onnx"
    )

    hash_v3 = calculate_sha256(
        MODEL_DIR / "global_v3.onnx"
    )

    assert len({hash_v1, hash_v2, hash_v3}) == 3

    print("Tum model surumlerinin hash degerleri farkli.")
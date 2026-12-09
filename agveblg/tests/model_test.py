import onnxruntime as ort
import numpy as np
import pytest
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models"


@pytest.mark.parametrize("version", [1, 2, 3])
def test_model(version):

    # Test edilecek model dosyasi
    model_path = MODEL_DIR / f"global_v{version}.onnx"

    # ONNX Runtime oturumu olustur
    session = ort.InferenceSession(
        str(model_path),
        providers=["CPUExecutionProvider"]
    )

    # Giris verisi
    input_data = np.array(
        [10.0],
        dtype=np.float32
    )

    # Modeli calistir
    result = session.run(
        None,
        {"input": input_data}
    )

    # Beklenen sonuc
    expected = 10.0 * version

    # Sonucu kontrol et
    assert np.allclose(result[0], [expected])

    print(f"Model surumu: v{version}")
    print(f"Giris: {input_data}")
    print(f"Cikis: {result[0]}")
    print("Test: BASARILI")
    print("-" * 40)


if __name__ == "__main__":

    test_model(1)
    test_model(2)
    test_model(3)

    print("Tum ONNX testleri basarili.")
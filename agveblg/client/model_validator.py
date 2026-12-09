import onnx
import onnxruntime as ort
import numpy as np

from google.protobuf.message import Message


# Harici dosya kullanan tensorleri reddet
def check_external_data(message):

    if isinstance(message, onnx.TensorProto):

        if (
            message.data_location == onnx.TensorProto.EXTERNAL
            or len(message.external_data) > 0
        ):
            raise ValueError(
                "Harici model verisine izin verilmiyor."
            )

    # Alt protobuf mesajlarini da kontrol et
    for field, value in message.ListFields():

        if field.message_type is None:
            continue

        if isinstance(value, Message):
            check_external_data(value)

        else:
            for item in value:
                check_external_data(item)


# ONNX dosyasini dogrula
def validate_model(model_bytes, version):

    try:

        # ONNX dosyasini bellekten yukle
        model = onnx.load_model_from_string(
            model_bytes
        )

        # Harici dosya bagimliligini kontrol et
        check_external_data(model)

        # ONNX yapisini kontrol et
        onnx.checker.check_model(model)

        # Modelin kendi surumunu kontrol et
        if model.model_version != version:
            raise ValueError(
                "ONNX model surumu uyusmuyor."
            )

        # ONNX Runtime oturumu olustur
        session = ort.InferenceSession(
            model_bytes,
            providers=["CPUExecutionProvider"]
        )

        # Test girisi
        input_data = np.array(
            [10.0],
            dtype=np.float32
        )

        # Modeli calistir
        result = session.run(
            ["output"],
            {"input": input_data}
        )

        # Test modellerimizin beklenen sonucu
        expected = np.array(
            [10.0 * version],
            dtype=np.float32
        )

        # Cikis boyutunu ve degerini kontrol et
        if (
            result[0].shape != expected.shape
            or not np.allclose(result[0], expected)
        ):
            raise ValueError(
                "ONNX test sonucu hatali."
            )

        return True

    except Exception as error:

        raise ValueError(
            f"ONNX dogrulama basarisiz: {error}"
        ) from error
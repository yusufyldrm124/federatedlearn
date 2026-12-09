import onnx
from onnx import helper, TensorProto
from pathlib import Path


# Projenin ana dizinini bul
BASE_DIR = Path(__file__).resolve().parent.parent

# Modellerin kaydedilecegi klasor
MODEL_DIR = BASE_DIR / "models"

# Klasor yoksa olustur
MODEL_DIR.mkdir(parents=True, exist_ok=True)


def create_onnx_model(version):

    # Giris bilgisi
    input_tensor = helper.make_tensor_value_info(
        "input",
        TensorProto.FLOAT,
        [1]
    )

    # Cikis bilgisi
    output_tensor = helper.make_tensor_value_info(
        "output",
        TensorProto.FLOAT,
        [1]
    )

    # Surume gore carpma katsayisi
    multiplier = helper.make_tensor(
        name="multiplier",
        data_type=TensorProto.FLOAT,
        dims=[1],
        vals=[float(version)]
    )

    # Carpma islemini olustur
    node = helper.make_node(
        "Mul",
        inputs=["input", "multiplier"],
        outputs=["output"]
    )

    # ONNX grafigini olustur
    graph = helper.make_graph(
        nodes=[node],
        name=f"Global_Model_v{version}",
        inputs=[input_tensor],
        outputs=[output_tensor],
        initializer=[multiplier]
    )

    # ONNX model dosyasini olustur
    model = helper.make_model(
        graph,
        producer_name="Federated_Secure_OTA",
        opset_imports=[
            helper.make_opsetid("", 13)
        ],
        ir_version=8
    )

    # Model surumunu belirt
    model.model_version = version

    # Modelin gecerliligini kontrol et
    onnx.checker.check_model(model)

    # Dosyanin kaydedilecegi konum
    model_path = MODEL_DIR / f"global_v{version}.onnx"

    # Modeli kaydet
    onnx.save(model, str(model_path))

    print(f"Model v{version} olusturuldu.")
    print(f"Dosya: {model_path}")
    print("-" * 50)


if __name__ == "__main__":

    print("ONNX dosyalari olusturuluyor...\n")

    create_onnx_model(1)
    create_onnx_model(2)
    create_onnx_model(3)

    print("Tum modeller basariyla olusturuldu.")
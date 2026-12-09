from pathlib import Path

import numpy as np
import onnx

from onnx import helper
from onnx import numpy_helper
from onnx import TensorProto


BASE_DIR = Path(__file__).resolve().parent.parent

BASE_MODEL = BASE_DIR / "models" / "global_v3.onnx"

MIB = 1024 * 1024


# Farkli boyutlarda gecerli ONNX modeli olustur
def create_performance_model(
        size_mib,
        output_dir):

    if (
        type(size_mib) is not int
        or not 1 <= size_mib <= 100
    ):
        raise ValueError(
            "Model boyutu 1-100 MiB arasinda olmali."
        )

    output_dir = Path(output_dir)

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    # Birinci asamada olusturdugumuz v3 modeli
    model = onnx.load(
        str(BASE_MODEL)
    )

    # Tekrarlanabilir rastgele tensor verisi
    rng = np.random.default_rng(
        42 + size_mib
    )

    payload = rng.integers(
        0,
        256,
        size=size_mib * MIB,
        dtype=np.uint8
    )

    # Modelin orijinal sonucunu degistirmemek icin
    payload[0] = 0

    # Tensoru ONNX modeline ekle
    model.graph.initializer.extend([
        numpy_helper.from_array(
            payload,
            name="benchmark_payload"
        ),
        numpy_helper.from_array(
            np.array(0, dtype=np.int64),
            name="benchmark_index"
        )
    ])

    # Orijinal cikisin adini degistir
    for node in model.graph.node:

        for index, name in enumerate(node.output):

            if name == "output":

                node.output[index] = (
                    "benchmark_original_output"
                )

    # Tensorun ilk elemanini al
    gather_node = helper.make_node(
        "Gather",
        inputs=[
            "benchmark_payload",
            "benchmark_index"
        ],
        outputs=["benchmark_selected"],
        axis=0
    )

    # Float formatina donustur
    cast_node = helper.make_node(
        "Cast",
        inputs=["benchmark_selected"],
        outputs=["benchmark_zero"],
        to=TensorProto.FLOAT
    )

    # Orijinal cikisa 0 ekle
    add_node = helper.make_node(
        "Add",
        inputs=[
            "benchmark_original_output",
            "benchmark_zero"
        ],
        outputs=["output"]
    )

    model.graph.node.extend([
        gather_node,
        cast_node,
        add_node
    ])

    model.model_version = 3

    # ONNX yapisini kontrol et
    onnx.checker.check_model(model)

    model_path = (
        output_dir / "global_v3.onnx"
    )

    onnx.save_model(
        model,
        str(model_path)
    )

    return model_path
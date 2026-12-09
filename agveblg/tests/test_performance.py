import csv
import pytest

from experiments.performance_models import (
    create_performance_model,
    MIB
)

from experiments.performance_benchmark import (
    METRICS,
    summarize_results,
    run_benchmarks
)

from client.model_validator import validate_model


# ==========================================
# TEST 1: GECERLI ONNX MODELI
# ==========================================

def test_performance_model(tmp_path):

    model_path = create_performance_model(
        size_mib=1,
        output_dir=tmp_path
    )

    assert model_path.is_file()

    assert model_path.stat().st_size >= MIB

    assert validate_model(
        model_path.read_bytes(),
        version=3
    ) is True

    print(
        "Performans modeli olusturuldu "
        "ve ONNX Runtime ile dogrulandi."
    )


# ==========================================
# TEST 2-4: GECERSIZ MODEL BOYUTLARI
# ==========================================

@pytest.mark.parametrize(
    "size",
    [0, 101, True]
)
def test_invalid_model_size(
        tmp_path,
        size):

    with pytest.raises(ValueError):

        create_performance_model(
            size_mib=size,
            output_dir=tmp_path
        )

    print(
        f"Gecersiz model boyutu reddedildi: {size}"
    )


# ==========================================
# TEST 5: ISTATISTIKSEL HESAPLAMALAR
# ==========================================

def test_summary_statistics():

    rows = []

    for trial, value in enumerate(
            [1.0, 3.0],
            start=1):

        row = {
            "target_size_mib": 1,
            "trial": trial
        }

        for metric in METRICS:

            row[metric] = value

        rows.append(row)

    summary = summarize_results(rows)

    result = next(
        row
        for row in summary
        if row["metric"] == "total_update_ms"
    )

    assert result["n"] == 2

    assert result["mean"] == 2.0

    assert result["median"] == 2.0

    assert result["min"] == 1.0

    assert result["max"] == 3.0

    assert result["std"] == pytest.approx(
        1.41421356
    )

    assert result["p95"] == pytest.approx(
        2.9
    )

    print(
        "Istatistiksel hesaplamalar dogru."
    )


# ==========================================
# TEST 6: GERCEK PERFORMANS DENEYI
# ==========================================

def test_real_benchmark(tmp_path):

    output_dir = tmp_path / "benchmark_results"

    rows, summary = run_benchmarks(
        sizes=[1],
        repeats=1,
        output_dir=output_dir,
        warmup=False
    )

    assert len(rows) == 1

    assert len(summary) == len(METRICS)

    row = rows[0]

    assert row["target_size_mib"] == 1

    assert row["model_mib"] >= 1

    assert row["package_mib"] > 0

    assert row["download_ms"] > 0

    assert row["validation_ms"] > 0

    assert row["atomic_install_ms"] > 0

    assert row["total_update_ms"] > 0

    assert row["cpu_percent"] >= 0

    assert (
        row["peak_rss_mib"]
        >= row["baseline_rss_mib"]
    )

    assert row["rss_delta_mib"] >= 0

    raw_path = (
        output_dir / "performance_raw.csv"
    )

    assert raw_path.is_file()

    assert (
        output_dir / "performance_summary.csv"
    ).is_file()

    assert (
        output_dir / "environment.json"
    ).is_file()

    with raw_path.open(
            encoding="utf-8-sig"
    ) as file:

        saved_rows = list(
            csv.DictReader(
                file,
                delimiter=";"
            )
        )

    assert len(saved_rows) == 1

    # 8 performans grafigi olusmali
    assert len(
        list(output_dir.glob("*.png"))
    ) == 8

    print(
        "Gercek HTTP performans deneyi "
        "basariyla tamamlandi."
    )
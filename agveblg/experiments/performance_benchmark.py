import argparse
import csv
import json
import platform
import socket
import statistics
import tempfile
import threading
import time

from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone
from importlib.metadata import version

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import onnxruntime as ort
import psutil
import uvicorn

from experiments.performance_models import (
    create_performance_model,
    MIB
)

from server.hash_generator import calculate_sha256

from server.key_generator import (
    generate_keys,
    load_private_key,
    load_public_key
)

from server.metadata_generator import (
    create_metadata,
    save_metadata
)

from server.signer import sign_metadata

from server.package_builder import build_package

from server.main import create_app

from client.downloader import (
    get_latest_version,
    download_package
)

from client.package_validator import validate_package

from client.state_manager import (
    initialize_state,
    commit_model,
    read_state
)


BASE_DIR = Path(__file__).resolve().parent.parent

RESULTS_DIR = BASE_DIR / "results" / "performance"

MODEL_VERSION = 3

DEVICE_ID = "Performance-Test-01"

DEFAULT_SIZES = [1, 10, 50, 100]


# ==========================================
# OLCULECEK METRIKLER
# ==========================================

METRICS = [
    "model_mib",
    "package_mib",
    "compression_savings_pct",
    "sha256_ms",
    "metadata_ms",
    "ed25519_sign_ms",
    "ed25519_verify_ms",
    "sign_stage_ms",
    "zip_ms",
    "latest_ms",
    "download_ms",
    "download_mib_s",
    "validation_ms",
    "atomic_install_ms",
    "total_update_ms",
    "runtime_load_ms",
    "inference_ms",
    "cpu_percent",
    "baseline_rss_mib",
    "peak_rss_mib",
    "rss_delta_mib"
]


# ==========================================
# SURE OLCUM FONKSIYONU
# ==========================================

def timed(function, *args, **kwargs):

    start = time.perf_counter()

    result = function(
        *args,
        **kwargs
    )

    elapsed_ms = (
        time.perf_counter() - start
    ) * 1000

    return result, elapsed_ms


# ==========================================
# CPU VE RAM OLCUMU
# ==========================================

class ResourceSampler:

    def __init__(self, interval=0.01):

        self.interval = interval

        self.process = psutil.Process()

        self.stop_event = threading.Event()

    def sample(self):

        current_rss = (
            self.process.memory_info().rss
        )

        self.peak_rss = max(
            self.peak_rss,
            current_rss
        )

    def sample_loop(self):

        while not self.stop_event.is_set():

            self.sample()

            self.stop_event.wait(
                self.interval
            )

    def __enter__(self):

        self.baseline_rss = (
            self.process.memory_info().rss
        )

        self.peak_rss = self.baseline_rss

        self.start_wall = time.perf_counter()

        self.start_cpu = time.process_time()

        self.thread = threading.Thread(
            target=self.sample_loop,
            daemon=True
        )

        self.thread.start()

        return self

    def __exit__(self, exc_type, exc, tb):

        wall_time = (
            time.perf_counter()
            - self.start_wall
        )

        cpu_time = (
            time.process_time()
            - self.start_cpu
        )

        self.stop_event.set()

        self.thread.join()

        self.sample()

        self.cpu_percent = (
            cpu_time / max(wall_time, 1e-9)
        ) * 100

        self.baseline_rss_mib = (
            self.baseline_rss / MIB
        )

        self.peak_rss_mib = (
            self.peak_rss / MIB
        )

        self.rss_delta_mib = (
            self.peak_rss
            - self.baseline_rss
        ) / MIB


# ==========================================
# GECICI GERCEK HTTP SUNUCUSU
# ==========================================

@contextmanager
def temporary_http_server(
        package_dir,
        db_path):

    app = create_app(
        package_dir=package_dir,
        db_path=db_path
    )

    # Isletim sisteminden bos bir port al
    with socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
    ) as sock:

        sock.bind(
            ("127.0.0.1", 0)
        )

        sock.listen(128)

        port = sock.getsockname()[1]

        config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            log_level="warning",
            access_log=False,
            lifespan="on"
        )

        server = uvicorn.Server(
            config
        )

        thread = threading.Thread(
            target=server.run,
            kwargs={"sockets": [sock]},
            daemon=True
        )

        thread.start()

        try:

            deadline = (
                time.monotonic() + 15
            )

            while not server.started:

                if (
                    not thread.is_alive()
                    or time.monotonic() > deadline
                ):
                    raise RuntimeError(
                        "Test HTTP sunucusu baslatilamadi."
                    )

                time.sleep(0.02)

            yield (
                f"http://127.0.0.1:{port}"
            )

        finally:

            server.should_exit = True

            thread.join(timeout=15)

            if thread.is_alive():

                raise RuntimeError(
                    "Test sunucusu kapatilamadi."
                )


# ==========================================
# TEK PERFORMANS DENEYI
# ==========================================

def measure_trial(
        model_path,
        target_size,
        trial,
        root,
        package_dir,
        private_path,
        public_path,
        server_url):

    model_path = Path(model_path)

    with tempfile.TemporaryDirectory(
            dir=root,
            prefix="trial_"
    ) as trial_dir:

        trial_dir = Path(trial_dir)

        state_root = (
            trial_dir / "client_state"
        )

        # Her deney v1 modeli ile baslar
        initialize_state(
            DEVICE_ID,
            state_root=state_root
        )

        # ==================================
        # 1. SHA-256
        # ==================================

        model_hash, sha256_ms = timed(
            calculate_sha256,
            model_path
        )

        # ==================================
        # 2. METADATA
        # ==================================

        metadata_start = time.perf_counter()

        metadata = create_metadata(
            version=MODEL_VERSION,
            federated_round=15,
            model_dir=model_path.parent,
            public_key_path=public_path
        )

        metadata_path = save_metadata(
            metadata,
            output_dir=trial_dir / "metadata"
        )

        metadata_ms = (
            time.perf_counter()
            - metadata_start
        ) * 1000

        if metadata["sha256"] != model_hash:

            raise RuntimeError(
                "Model hash degeri degismis."
            )

        metadata_bytes = (
            metadata_path.read_bytes()
        )

        # ==================================
        # 3. ED25519 KRIPTOGRAFIK ISLEMLERI
        # ==================================

        private_key = load_private_key(
            private_path
        )

        public_key = load_public_key(
            public_path
        )

        signature, ed25519_sign_ms = timed(
            private_key.sign,
            metadata_bytes
        )

        _, ed25519_verify_ms = timed(
            public_key.verify,
            signature,
            metadata_bytes
        )

        # Projedeki gercek imzalama modulu
        signature_path, sign_stage_ms = timed(
            sign_metadata,
            metadata_path=metadata_path,
            private_key_path=private_path,
            model_dir=model_path.parent,
            output_dir=trial_dir / "signatures"
        )

        # ==================================
        # 4. ZIP PAKETLEME
        # ==================================

        package_path, zip_ms = timed(
            build_package,
            version=MODEL_VERSION,
            model_dir=model_path.parent,
            metadata_dir=metadata_path.parent,
            signature_dir=signature_path.parent,
            output_dir=package_dir,
            public_key_path=public_path
        )

        model_size = (
            model_path.stat().st_size
        )

        package_size = (
            package_path.stat().st_size
        )

        raw_size = (
            model_size
            + metadata_path.stat().st_size
            + signature_path.stat().st_size
        )

        compression_savings = (
            1 - package_size / raw_size
        ) * 100

        # ==================================
        # 5. OTA GUNCELLEME VE KAYNAK OLCUMU
        # ==================================

        with ResourceSampler() as resources:

            update_start = time.perf_counter()

            # Gercek HTTP /latest istegi
            latest, latest_ms = timed(
                get_latest_version,
                server_url=server_url
            )

            if latest["version"] != MODEL_VERSION:

                raise RuntimeError(
                    "Beklenmeyen sunucu surumu."
                )

            # Gercek HTTP paket indirme
            downloaded_path, download_ms = timed(
                download_package,
                version=MODEL_VERSION,
                expected_size=latest["package_size"],
                download_dir=trial_dir / "downloads",
                server_url=server_url
            )

            # Tum guvenlik kontrolleri
            verified, validation_ms = timed(
                validate_package,
                package_path=downloaded_path,
                expected_version=MODEL_VERSION,
                public_key_path=public_path
            )

            # Anti-Rollback ve atomik kurulum
            installed_state, atomic_install_ms = timed(
                commit_model,
                device_id=DEVICE_ID,
                new_version=verified.metadata["version"],
                model_bytes=verified.model_bytes,
                state_root=state_root
            )

            total_update_ms = (
                time.perf_counter()
                - update_start
            ) * 1000

        # ==================================
        # 6. AKTIF MODEL DOGRULAMASI
        # ==================================

        active_state = read_state(
            DEVICE_ID,
            state_root
        )

        if (
            active_state != installed_state
            or active_state.version != MODEL_VERSION
            or active_state.sha256 != model_hash
        ):

            raise RuntimeError(
                "Kalici model dogrulamasi basarisiz."
            )

        # ONNX Runtime yukleme suresi
        session, runtime_load_ms = timed(
            ort.InferenceSession,
            active_state.model_bytes,
            providers=["CPUExecutionProvider"]
        )

        input_data = np.array(
            [10.0],
            dtype=np.float32
        )

        # ONNX tahmin suresi
        output, inference_ms = timed(
            session.run,
            ["output"],
            {"input": input_data}
        )

        if not np.allclose(
            output[0],
            [30.0]
        ):

            raise RuntimeError(
                "Aktif model ciktisi hatali."
            )

        download_speed = (
            package_size / MIB
        ) / max(
            download_ms / 1000,
            1e-9
        )

        # ==================================
        # 7. DENEY SONUCLARI
        # ==================================

        result = {
            "target_size_mib": target_size,
            "trial": trial,
            "model_mib": model_size / MIB,
            "package_mib": package_size / MIB,
            "compression_savings_pct": compression_savings,
            "sha256_ms": sha256_ms,
            "metadata_ms": metadata_ms,
            "ed25519_sign_ms": ed25519_sign_ms,
            "ed25519_verify_ms": ed25519_verify_ms,
            "sign_stage_ms": sign_stage_ms,
            "zip_ms": zip_ms,
            "latest_ms": latest_ms,
            "download_ms": download_ms,
            "download_mib_s": download_speed,
            "validation_ms": validation_ms,
            "atomic_install_ms": atomic_install_ms,
            "total_update_ms": total_update_ms,
            "runtime_load_ms": runtime_load_ms,
            "inference_ms": inference_ms,
            "cpu_percent": resources.cpu_percent,
            "baseline_rss_mib": resources.baseline_rss_mib,
            "peak_rss_mib": resources.peak_rss_mib,
            "rss_delta_mib": resources.rss_delta_mib
        }

        print("\nDENEY SONUCU")

        print(f"Model boyutu: {target_size} MiB")

        print(f"Tekrar: {trial}")

        print(
            f"Toplam guncelleme: "
            f"{total_update_ms:.3f} ms"
        )

        print(
            f"Tepe RAM: "
            f"{resources.peak_rss_mib:.2f} MiB"
        )

        print(
            f"CPU: "
            f"%{resources.cpu_percent:.2f}"
        )

        print(f"Model ciktisi: {output[0]}")

        return result


# ==========================================
# ISTATISTIKSEL ANALIZ
# ==========================================

def summarize_results(rows):

    summary = []

    sizes = sorted({
        row["target_size_mib"]
        for row in rows
    })

    for size in sizes:

        group = [
            row for row in rows
            if row["target_size_mib"] == size
        ]

        for metric in METRICS:

            values = [
                row[metric]
                for row in group
            ]

            summary.append({
                "target_size_mib": size,
                "metric": metric,
                "n": len(values),
                "mean": statistics.mean(values),
                "median": statistics.median(values),
                "std": (
                    statistics.stdev(values)
                    if len(values) > 1
                    else 0.0
                ),
                "min": min(values),
                "max": max(values),
                "p95": float(
                    np.percentile(values, 95)
                )
            })

    return summary


# ==========================================
# CSV KAYDET
# ==========================================

def write_csv(path, rows):

    with Path(path).open(
            "w",
            newline="",
            encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0].keys()),
            delimiter=";"
        )

        writer.writeheader()

        writer.writerows(rows)


# ==========================================
# PERFORMANS GRAFIKLERI
# ==========================================

def create_graphs(summary, output_dir):

    output_dir = Path(output_dir)

    def draw(
            metrics,
            title,
            ylabel,
            filename):

        fig, ax = plt.subplots(
            figsize=(10, 6)
        )

        for metric, label in metrics:

            selected = [
                row for row in summary
                if row["metric"] == metric
            ]

            x = [
                row["target_size_mib"]
                for row in selected
            ]

            y = [
                row["mean"]
                for row in selected
            ]

            ax.plot(
                x,
                y,
                marker="o",
                linewidth=2,
                label=label
            )

        ax.set_title(title)

        ax.set_xlabel(
            "Target tensor size (MiB)"
        )

        ax.set_ylabel(ylabel)

        ax.grid(
            True,
            alpha=0.3
        )

        ax.legend()

        fig.tight_layout()

        fig.savefig(
            output_dir / filename,
            dpi=200
        )

        plt.close(fig)

    draw(
        [
            ("sha256_ms", "SHA-256"),
            ("sign_stage_ms", "Signing stage"),
            ("zip_ms", "ZIP packaging")
        ],
        "Server-side processing",
        "Time (ms)",
        "01_server_performance.png"
    )

    draw(
        [
            ("ed25519_sign_ms", "Sign"),
            ("ed25519_verify_ms", "Verify")
        ],
        "Ed25519 operations",
        "Time (ms)",
        "02_ed25519_performance.png"
    )

    draw(
        [
            ("download_ms", "HTTP download"),
            ("validation_ms", "Security validation"),
            ("atomic_install_ms", "Atomic install"),
            ("total_update_ms", "Total update")
        ],
        "OTA update performance",
        "Time (ms)",
        "03_update_performance.png"
    )

    draw(
        [
            ("model_mib", "ONNX model"),
            ("package_mib", "ZIP package")
        ],
        "Model and package sizes",
        "Size (MiB)",
        "04_package_sizes.png"
    )

    draw(
        [
            ("peak_rss_mib", "Peak RSS"),
            ("baseline_rss_mib", "Baseline RSS"),
            ("rss_delta_mib", "Peak RSS increase")
        ],
        "OTA memory usage",
        "Memory (MiB)",
        "05_memory_usage.png"
    )

    draw(
        [
            ("cpu_percent", "Process CPU")
        ],
        "OTA CPU usage",
        "CPU usage (%)",
        "06_cpu_usage.png"
    )

    draw(
        [
            ("download_mib_s", "HTTP throughput")
        ],
        "HTTP download throughput",
        "MiB/s",
        "07_download_speed.png"
    )

    draw(
        [
            ("runtime_load_ms", "Runtime load"),
            ("inference_ms", "Inference")
        ],
        "ONNX Runtime performance",
        "Time (ms)",
        "08_onnx_runtime.png"
    )


# ==========================================
# DENEY ORTAMINI KAYDET
# ==========================================

def save_environment(
        output_dir,
        sizes,
        repeats,
        warmup):

    information = {
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "python": platform.python_version(),
        "logical_cpu_count": psutil.cpu_count(),
        "system_ram_gib": (
            psutil.virtual_memory().total
            / (1024 ** 3)
        ),
        "packages": {
            name: version(name)
            for name in [
                "onnx",
                "onnxruntime",
                "numpy",
                "cryptography",
                "fastapi",
                "uvicorn",
                "requests",
                "psutil"
            ]
        },
        "target_sizes_mib": sizes,
        "repeats": repeats,
        "warmup": warmup,
        "network": "Localhost HTTP",
        "execution_provider": "CPUExecutionProvider",
        "rss_sample_interval_ms": 10,
        "payload_seed": "42 + target_size_mib"
    }

    path = (
        Path(output_dir) / "environment.json"
    )

    path.write_text(
        json.dumps(
            information,
            indent=4
        ),
        encoding="utf-8"
    )


# ==========================================
# TUM PERFORMANS DENEYLERINI CALISTIR
# ==========================================

def run_benchmarks(
        sizes,
        repeats,
        output_dir,
        warmup=True):

    sizes = list(sizes)

    if (
        not sizes
        or any(
            type(size) is not int
            or not 1 <= size <= 100
            for size in sizes
        )
        or len(set(sizes)) != len(sizes)
    ):

        raise ValueError(
            "Model boyutlari 1-100 arasinda "
            "ve birbirinden farkli olmali."
        )

    if type(repeats) is not int or repeats < 1:

        raise ValueError(
            "Tekrar sayisi en az 1 olmali."
        )

    sizes.sort()

    output_dir = Path(output_dir)

    # Onceki raporlarin uzerine yazma
    output_dir.mkdir(
        parents=True,
        exist_ok=False
    )

    rows = []

    with tempfile.TemporaryDirectory(
            prefix="ota_performance_"
    ) as temp_dir:

        root = Path(temp_dir)

        private_path, public_path = generate_keys(
            root / "keys"
        )

        package_dir = root / "packages"

        package_dir.mkdir()

        with temporary_http_server(
            package_dir,
            root / "test_server.db"
        ) as server_url:

            print(
                f"Test sunucusu: {server_url}"
            )

            for index, size in enumerate(sizes):

                print("\n" + "=" * 60)

                print(
                    f"{size} MiB ONNX modeli hazirlaniyor."
                )

                model_path = create_performance_model(
                    size_mib=size,
                    output_dir=root / f"models_{size}"
                )

                # Ilk modelde isinma calistirmasi
                if warmup and index == 0:

                    print("\nIsinma calistirmasi...")

                    measure_trial(
                        model_path,
                        size,
                        0,
                        root,
                        package_dir,
                        private_path,
                        public_path,
                        server_url
                    )

                # Kaydedilecek gercek olcumler
                for trial in range(
                    1,
                    repeats + 1
                ):

                    row = measure_trial(
                        model_path,
                        size,
                        trial,
                        root,
                        package_dir,
                        private_path,
                        public_path,
                        server_url
                    )

                    rows.append(row)

                # Artik gerekli olmayan model silinir
                model_path.unlink()

    # Istatistiksel sonuclari olustur
    summary = summarize_results(rows)

    write_csv(
        output_dir / "performance_raw.csv",
        rows
    )

    write_csv(
        output_dir / "performance_summary.csv",
        summary
    )

    create_graphs(
        summary,
        output_dir
    )

    # Tamamlanan deneyin ortam bilgileri
    save_environment(
        output_dir,
        sizes,
        repeats,
        warmup
    )

    print("\n" + "=" * 60)

    print("PERFORMANS DENEYLERI TAMAMLANDI")

    print(f"Toplam olcum: {len(rows)}")

    print(f"Sonuc klasoru: {output_dir}")

    for row in summary:

        if row["metric"] == "total_update_ms":

            print(
                f"{row['target_size_mib']} MiB | "
                f"Ortalama OTA: {row['mean']:.3f} ms"
            )

    return rows, summary


# ==========================================
# ANA PROGRAM
# ==========================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Secure OTA Performance Benchmark"
    )

    parser.add_argument(
        "--sizes",
        nargs="+",
        type=int,
        default=DEFAULT_SIZES
    )

    parser.add_argument(
        "--repeats",
        type=int,
        default=3
    )

    args = parser.parse_args()

    run_name = datetime.now().strftime(
        "run_%Y%m%d_%H%M%S_%f"
    )

    run_benchmarks(
        sizes=args.sizes,
        repeats=args.repeats,
        output_dir=RESULTS_DIR / run_name
    )
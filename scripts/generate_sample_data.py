"""
Örnek (sentetik) test verisi üretir.

Buradaki sayıların hiçbiri gerçek bir cihazdan ölçülmemiştir. Amaç, bir
TV'ye bağlanmadan analizlerin, karşılaştırmanın ve HTML raporun nasıl
çalıştığını gösterebilmektir.

Kullanım:
    python scripts/generate_sample_data.py
"""

from __future__ import annotations

import argparse
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = PROJECT_DIR / "data" / "sample"

MEM_TOTAL_KB = 2_048_000

# Senaryo adı, örnek sayısı, ortalama kullanılan RAM (MB), ortalama yük (load_1m)
SCENARIOS = [
    ("idle", 16, 610, 1.2),
    ("home_screen", 12, 705, 2.4),
    ("browser", 12, 860, 3.1),
    ("video_playback", 36, 1010, 4.6),
    ("after_video", 12, 720, 2.2),
]

# Proses adı, senaryo bazında ortalama RSS (MB)
PROCESSES = {
    "ui_shell": {"home_screen": 180, "video_playback": 195, "after_video": 182},
    "media_server": {"home_screen": 45, "video_playback": 140, "after_video": 52},
    "web_engine": {"home_screen": 90, "video_playback": 96, "after_video": 91},
    "app_worker": {"home_screen": 38, "video_playback": 61, "after_video": 40},
    "httpd": {"home_screen": 2, "video_playback": 2, "after_video": 2},
}


def generate_system_csv(
    path: Path,
    rng: random.Random,
    video_extra_mb: float,
) -> None:
    start = datetime(2026, 1, 15, 10, 0, 0)
    timestamp = start

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "timestamp", "phase", "mem_total_kb", "mem_free_kb",
            "mem_available_kb", "mem_used_kb", "buffers_kb", "cached_kb",
            "load_1m", "load_5m", "load_15m",
        ])

        for phase, count, used_mb, load in SCENARIOS:
            if phase == "video_playback":
                used_mb += video_extra_mb

            for _ in range(count):
                used_kb = int(rng.gauss(used_mb, 12) * 1024)
                cached_kb = int(rng.gauss(520, 15) * 1024)
                buffers_kb = int(rng.gauss(5, 0.3) * 1024)
                free_kb = MEM_TOTAL_KB - used_kb - cached_kb - buffers_kb
                available_kb = free_kb + int(cached_kb * 0.8)
                load_1m = max(0.1, rng.gauss(load, 0.3))

                writer.writerow([
                    timestamp.strftime("%Y-%m-%d_%H:%M:%S"),
                    phase,
                    MEM_TOTAL_KB,
                    free_kb,
                    available_kb,
                    used_kb,
                    buffers_kb,
                    cached_kb,
                    f"{load_1m:.2f}",
                    f"{load_1m * 0.9:.2f}",
                    f"{load_1m * 0.7:.2f}",
                ])
                timestamp += timedelta(seconds=5)


def generate_process_csv(path: Path, rng: random.Random) -> None:
    start = datetime(2026, 1, 15, 10, 5, 0)

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["timestamp", "phase", "pid", "process_name", "rss_kb"])

        for index, phase in enumerate(["home_screen", "video_playback", "after_video"]):
            timestamp = start + timedelta(minutes=index * 3)
            pid = 800

            for name, usage in PROCESSES.items():
                # media_server iki worker proses olarak çalışıyor gibi gösterilir.
                copies = 2 if name == "media_server" else 1

                for _ in range(copies):
                    rss_mb = rng.gauss(usage[phase] / copies, 1.5)
                    writer.writerow([
                        timestamp.strftime("%Y-%m-%d_%H:%M:%S"),
                        phase,
                        pid,
                        name,
                        int(rss_mb * 1024),
                    ])
                    pid += rng.randint(3, 40)


def generate_detail_csv(path: Path) -> None:
    rows = [
        # phase, free, available, cached, unevictable, swap_free, anon, mapped, shmem, slab, sreclaimable, sunreclaim, vmalloc
        ("home_screen", 520, 1180, 510, 12, 0, 410, 160, 24, 70, 32, 38, 18),
        ("video_playback", 250, 900, 525, 12, 0, 640, 205, 60, 84, 36, 48, 31),
        ("after_video", 500, 1160, 515, 12, 0, 425, 162, 26, 72, 33, 39, 19),
    ]

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "phase", "mem_free_kb", "mem_available_kb", "cached_kb",
            "unevictable_kb", "swap_free_kb", "anon_pages_kb", "mapped_kb",
            "shmem_kb", "slab_kb", "sreclaimable_kb", "sunreclaim_kb",
            "vmalloc_used_kb",
        ])

        for phase, *values_mb in rows:
            writer.writerow([phase, *(value * 1024 for value in values_mb)])


def main() -> None:
    parser = argparse.ArgumentParser(description="Sentetik örnek test verisi üretir.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)

    generate_system_csv(args.output_dir / "all_scenarios.csv", rng, video_extra_mb=0)
    # Karşılaştırma örneği için ikinci bir "yeni yazılım sürümü" testi:
    # video oynatma sırasında ~45 MB daha fazla RAM kullanıyor.
    generate_system_csv(args.output_dir / "all_scenarios_new_build.csv", rng, video_extra_mb=45)
    generate_process_csv(args.output_dir / "process_snapshots.csv", rng)
    generate_detail_csv(args.output_dir / "memory_detail.csv")

    print(f"Örnek veriler oluşturuldu: {args.output_dir}")


if __name__ == "__main__":
    main()

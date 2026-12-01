from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parent.parent

DEFAULT_INPUT = PROJECT_DIR / "data" / "processed" / "all_scenarios.csv"
DEFAULT_OUTPUT_DIR = PROJECT_DIR / "reports"

REQUIRED_COLUMNS = {
    "timestamp",
    "phase",
    "mem_total_kb",
    "mem_free_kb",
    "mem_available_kb",
    "mem_used_kb",
    "buffers_kb",
    "cached_kb",
    "load_1m",
    "load_5m",
    "load_15m",
}

PHASE_ORDER = [
    "idle",
    "home_screen",
    "browser",
    "video_playback",
    "after_video",
]


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Smart TV kullanım senaryolarına ait sistem belleği "
            "verilerini analiz eder."
        )
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help="Analiz edilecek CSV dosyası.",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Raporların kaydedileceği klasör.",
    )

    parser.add_argument(
        "--prefix",
        default="performance",
        help="Oluşturulan rapor dosyalarının isim öneki.",
    )

    parser.add_argument(
        "--title",
        default="Smart TV RAM Usage by Scenario",
        help="Grafikte kullanılacak başlık.",
    )

    return parser.parse_args()


def load_and_validate_data(input_file: Path) -> pd.DataFrame:
    input_file = input_file.expanduser().resolve()

    if not input_file.exists():
        raise FileNotFoundError(
            f"Girdi dosyası bulunamadı: {input_file}"
        )

    dataframe = pd.read_csv(input_file)

    missing_columns = REQUIRED_COLUMNS - set(dataframe.columns)

    if missing_columns:
        missing_text = ", ".join(sorted(missing_columns))

        raise ValueError(
            f"CSV dosyasında eksik sütunlar var: {missing_text}"
        )

    if dataframe.empty:
        raise ValueError("CSV dosyasında analiz edilecek veri yok.")

    numeric_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in {"timestamp", "phase"}
    ]

    for column in numeric_columns:
        dataframe[column] = pd.to_numeric(
            dataframe[column],
            errors="coerce",
        )

    invalid_rows = dataframe[numeric_columns].isna().any(axis=1)

    if invalid_rows.any():
        invalid_count = int(invalid_rows.sum())

        print(
            f"Uyarı: {invalid_count} bozuk ölçüm satırı "
            "analizden çıkarıldı."
        )

        dataframe = dataframe.loc[~invalid_rows].copy()

    if dataframe.empty:
        raise ValueError(
            "Bozuk satırlar çıkarıldıktan sonra veri kalmadı."
        )

    dataframe["timestamp"] = pd.to_datetime(
        dataframe["timestamp"],
        format="%Y-%m-%d_%H:%M:%S",
        errors="coerce",
    )

    dataframe["mem_used_mb"] = (
        dataframe["mem_used_kb"] / 1024
    )

    dataframe["mem_available_mb"] = (
        dataframe["mem_available_kb"] / 1024
    )

    return dataframe


def create_summary(dataframe: pd.DataFrame) -> pd.DataFrame:
    summary = dataframe.groupby("phase").agg(
        sample_count=("mem_used_mb", "count"),
        average_ram_mb=("mem_used_mb", "mean"),
        minimum_ram_mb=("mem_used_mb", "min"),
        maximum_ram_mb=("mem_used_mb", "max"),
        ram_std_mb=("mem_used_mb", "std"),
        average_available_mb=("mem_available_mb", "mean"),
        average_load_1m=("load_1m", "mean"),
        maximum_load_1m=("load_1m", "max"),
    )

    phase_order = [
        phase
        for phase in PHASE_ORDER
        if phase in summary.index
    ]

    other_phases = [
        phase
        for phase in summary.index
        if phase not in phase_order
    ]

    summary = summary.reindex(phase_order + other_phases)

    return summary.round(2)


def create_ram_chart(
    dataframe: pd.DataFrame,
    output_file: Path,
    title: str,
) -> None:
    plt.figure(figsize=(11, 6))

    phases = [
        phase
        for phase in PHASE_ORDER
        if phase in dataframe["phase"].values
    ]

    phases.extend(
        phase
        for phase in dataframe["phase"].unique()
        if phase not in phases
    )

    for phase in phases:
        phase_data = (
            dataframe[dataframe["phase"] == phase]
            .reset_index(drop=True)
        )

        plt.plot(
            phase_data.index + 1,
            phase_data["mem_used_mb"],
            marker="o",
            label=phase,
        )

    plt.title(title)
    plt.xlabel("Measurement number")
    plt.ylabel("Used RAM (MB)")
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        output_file,
        dpi=150,
    )

    plt.close()


def create_average_chart(
    summary: pd.DataFrame,
    output_file: Path,
) -> None:
    summary["average_ram_mb"].plot(
        kind="bar",
        figsize=(10, 6),
    )

    plt.title("Average RAM Usage by Scenario")
    plt.xlabel("Scenario")
    plt.ylabel("Average used RAM (MB)")
    plt.xticks(rotation=25, ha="right")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        output_file,
        dpi=150,
    )

    plt.close()


def create_findings(summary: pd.DataFrame) -> list[str]:
    findings: list[str] = []

    required_phases = {
        "home_screen",
        "video_playback",
        "after_video",
    }

    if not required_phases.issubset(summary.index):
        findings.append(
            "Home screen, video playback ve after video "
            "aşamalarının tamamı bulunmadığı için bellek "
            "geri kazanım analizi yapılamadı."
        )

        return findings

    home_ram = float(
        summary.loc["home_screen", "average_ram_mb"]
    )

    video_ram = float(
        summary.loc["video_playback", "average_ram_mb"]
    )

    after_ram = float(
        summary.loc["after_video", "average_ram_mb"]
    )

    video_increase = video_ram - home_ram
    memory_recovered = video_ram - after_ram
    remaining_difference = after_ram - home_ram

    if video_increase != 0:
        recovery_ratio = (
            memory_recovered / video_increase
        ) * 100
    else:
        recovery_ratio = 0.0

    findings.extend(
        [
            (
                "Video oynatma sırasında ortalama RAM değişimi: "
                f"{video_increase:+.2f} MB"
            ),
            (
                "Video kapatıldıktan sonra geri kazanılan RAM: "
                f"{memory_recovered:.2f} MB"
            ),
            (
                "Video sonrası başlangıç seviyesine göre fark: "
                f"{remaining_difference:+.2f} MB"
            ),
            (
                "Tahmini bellek geri kazanım oranı: "
                f"{recovery_ratio:.2f}%"
            ),
        ]
    )

    tolerance_mb = 20

    if abs(remaining_difference) <= tolerance_mb:
        findings.append(
            "Sonuç: Bellek kullanımı tolerans aralığında "
            "başlangıç seviyesine dönmüştür."
        )
    elif remaining_difference > tolerance_mb:
        findings.append(
            "Sonuç: Video sonrasında başlangıç seviyesinin "
            "üzerinde bellek kullanımı görülmüştür. Daha uzun "
            "ve tekrarlı test yapılması önerilir."
        )
    else:
        findings.append(
            "Sonuç: Video sonrasında başlangıca göre daha düşük "
            "RAM kullanımı ölçülmüştür."
        )

    return findings


def main() -> None:
    arguments = parse_arguments()

    input_file = arguments.input.expanduser().resolve()
    output_dir = arguments.output_dir.expanduser().resolve()

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    dataframe = load_and_validate_data(input_file)
    summary = create_summary(dataframe)
    findings = create_findings(summary)

    summary_file = (
        output_dir
        / f"{arguments.prefix}_summary.csv"
    )

    timeline_chart = (
        output_dir
        / f"{arguments.prefix}_ram_timeline.png"
    )

    average_chart = (
        output_dir
        / f"{arguments.prefix}_average_ram.png"
    )

    findings_file = (
        output_dir
        / f"{arguments.prefix}_findings.txt"
    )

    summary.to_csv(summary_file)

    create_ram_chart(
        dataframe=dataframe,
        output_file=timeline_chart,
        title=arguments.title,
    )

    create_average_chart(
        summary=summary,
        output_file=average_chart,
    )

    findings_file.write_text(
        "\n".join(findings) + "\n",
        encoding="utf-8",
    )

    print("\n=== SMART TV PERFORMANCE SUMMARY ===\n")
    print(summary)

    print("\n=== AUTOMATIC FINDINGS ===\n")

    for finding in findings:
        print(f"- {finding}")

    print("\nOluşturulan raporlar:")
    print(summary_file)
    print(timeline_chart)
    print(average_chart)
    print(findings_file)


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, ValueError, pd.errors.ParserError) as error:
        print(f"\nHATA: {error}")
        raise SystemExit(1) from error

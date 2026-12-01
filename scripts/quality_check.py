from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parent.parent

DEFAULT_INPUT = (
    PROJECT_DIR
    / "data"
    / "processed"
    / "all_scenarios.csv"
)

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

TARGET_SAMPLE_COUNTS = {
    "idle": 12,
    "home_screen": 12,
    "browser": 12,
    "video_playback": 30,
    "after_video": 12,
}


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Smart TV performans veri setinin ölçüm "
            "kalitesini değerlendirir."
        )
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help="Kontrol edilecek senaryo CSV dosyası.",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Kalite raporlarının kaydedileceği klasör.",
    )

    parser.add_argument(
        "--prefix",
        default="quality",
        help="Rapor dosyalarının isim öneki.",
    )

    return parser.parse_args()


def load_data(input_file: Path) -> pd.DataFrame:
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
        raise ValueError("CSV dosyasında ölçüm bulunmuyor.")

    return dataframe


def calculate_quality(
    dataframe: pd.DataFrame,
) -> tuple[pd.DataFrame, list[str], float]:
    findings: list[str] = []
    components: list[dict[str, float | str]] = []

    # 1. Gerekli aşamaların bulunması: 30 puan
    available_phases = set(dataframe["phase"].dropna().unique())

    present_phase_count = sum(
        phase in available_phases
        for phase in TARGET_SAMPLE_COUNTS
    )

    phase_score = (
        present_phase_count
        / len(TARGET_SAMPLE_COUNTS)
        * 30
    )

    missing_phases = [
        phase
        for phase in TARGET_SAMPLE_COUNTS
        if phase not in available_phases
    ]

    if missing_phases:
        findings.append(
            "Eksik test aşamaları: "
            + ", ".join(missing_phases)
        )
    else:
        findings.append(
            "Gerekli test aşamalarının tamamı bulunuyor."
        )

    components.append(
        {
            "component": "Test aşamaları",
            "score": phase_score,
            "maximum": 30,
        }
    )

    # 2. Ölçüm sayılarının yeterliliği: 25 puan
    sample_ratios = []

    for phase, target_count in TARGET_SAMPLE_COUNTS.items():
        actual_count = int(
            (dataframe["phase"] == phase).sum()
        )

        ratio = min(actual_count / target_count, 1.0)
        sample_ratios.append(ratio)

        findings.append(
            f"{phase}: {actual_count} ölçüm "
            f"(hedef en az {target_count})"
        )

    sample_score = (
        sum(sample_ratios)
        / len(sample_ratios)
        * 25
    )

    components.append(
        {
            "component": "Ölçüm sayısı",
            "score": sample_score,
            "maximum": 25,
        }
    )

    # 3. Sayısal alanların geçerliliği: 15 puan
    numeric_columns = sorted(
        REQUIRED_COLUMNS - {"timestamp", "phase"}
    )

    numeric_data = dataframe[numeric_columns].apply(
        pd.to_numeric,
        errors="coerce",
    )

    valid_numeric_ratio = (
        1
        - numeric_data.isna().any(axis=1).mean()
    )

    numeric_score = valid_numeric_ratio * 15

    invalid_numeric_count = int(
        numeric_data.isna().any(axis=1).sum()
    )

    findings.append(
        f"Bozuk sayısal ölçüm satırı: "
        f"{invalid_numeric_count}"
    )

    components.append(
        {
            "component": "Sayısal veri",
            "score": numeric_score,
            "maximum": 15,
        }
    )

    # 4. Zaman damgalarının geçerliliği: 10 puan
    timestamps = pd.to_datetime(
        dataframe["timestamp"],
        format="%Y-%m-%d_%H:%M:%S",
        errors="coerce",
    )

    valid_timestamp_ratio = timestamps.notna().mean()
    timestamp_score = valid_timestamp_ratio * 10

    invalid_timestamp_count = int(
        timestamps.isna().sum()
    )

    findings.append(
        f"Geçersiz zaman damgası: "
        f"{invalid_timestamp_count}"
    )

    components.append(
        {
            "component": "Zaman damgası",
            "score": timestamp_score,
            "maximum": 10,
        }
    )

    # 5. Ölçüm aralığı düzeni: 15 puan
    interval_results: list[bool] = []

    timestamp_dataframe = dataframe.copy()
    timestamp_dataframe["parsed_timestamp"] = timestamps

    for phase in TARGET_SAMPLE_COUNTS:
        phase_data = (
            timestamp_dataframe[
                timestamp_dataframe["phase"] == phase
            ]
            .dropna(subset=["parsed_timestamp"])
            .sort_values("parsed_timestamp")
        )

        differences = (
            phase_data["parsed_timestamp"]
            .diff()
            .dt.total_seconds()
            .dropna()
        )

        if differences.empty:
            continue

        # Hedef 5 saniye; 3–7 saniye arası kabul edilir.
        interval_results.extend(
            differences.between(3, 7).tolist()
        )

    if interval_results:
        regular_interval_ratio = (
            sum(interval_results)
            / len(interval_results)
        )
    else:
        regular_interval_ratio = 0.0

    interval_score = regular_interval_ratio * 15

    findings.append(
        "3–7 saniye aralığında kalan ölçüm geçişleri: "
        f"%{regular_interval_ratio * 100:.2f}"
    )

    components.append(
        {
            "component": "Örnekleme düzeni",
            "score": interval_score,
            "maximum": 15,
        }
    )

    # 6. Yinelenen satır kontrolü: 5 puan
    duplicate_count = int(
        dataframe.duplicated().sum()
    )

    duplicate_score = 5.0 if duplicate_count == 0 else 0.0

    findings.append(
        f"Tamamen yinelenen ölçüm satırı: "
        f"{duplicate_count}"
    )

    components.append(
        {
            "component": "Tekrarsız veri",
            "score": duplicate_score,
            "maximum": 5,
        }
    )

    component_dataframe = pd.DataFrame(components)
    total_score = float(component_dataframe["score"].sum())

    if total_score >= 90:
        grade = "A — Yüksek kaliteli test"
    elif total_score >= 75:
        grade = "B — Kullanılabilir test"
    elif total_score >= 60:
        grade = "C — Geliştirilmesi gereken test"
    else:
        grade = "D — Güvenilirliği düşük test"

    findings.insert(
        0,
        f"Toplam test kalitesi: {total_score:.2f}/100"
    )

    findings.insert(
        1,
        f"Kalite sınıfı: {grade}"
    )

    return component_dataframe, findings, total_score


def create_chart(
    components: pd.DataFrame,
    output_file: Path,
) -> None:
    chart_data = components.set_index("component")

    chart_data["score"].plot(
        kind="bar",
        figsize=(10, 6),
    )

    plt.title("Test Quality Score Components")
    plt.xlabel("Quality component")
    plt.ylabel("Score")
    plt.xticks(rotation=25, ha="right")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        output_file,
        dpi=150,
    )

    plt.close()


def main() -> None:
    arguments = parse_arguments()

    input_file = arguments.input.expanduser().resolve()
    output_dir = arguments.output_dir.expanduser().resolve()

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    dataframe = load_data(input_file)

    components, findings, total_score = (
        calculate_quality(dataframe)
    )

    components_file = (
        output_dir
        / f"{arguments.prefix}_components.csv"
    )

    findings_file = (
        output_dir
        / f"{arguments.prefix}_report.txt"
    )

    chart_file = (
        output_dir
        / f"{arguments.prefix}_components.png"
    )

    components.to_csv(
        components_file,
        index=False,
    )

    findings_file.write_text(
        "\n".join(findings) + "\n",
        encoding="utf-8",
    )

    create_chart(
        components=components,
        output_file=chart_file,
    )

    print("\n=== TEST QUALITY ANALYSIS ===\n")

    for finding in findings:
        print(f"- {finding}")

    print("\nPuan bileşenleri:")
    print(components.round(2))

    print("\nOluşturulan raporlar:")
    print(components_file)
    print(findings_file)
    print(chart_file)


if __name__ == "__main__":
    try:
        main()
    except (
        FileNotFoundError,
        ValueError,
        pd.errors.ParserError,
    ) as error:
        print(f"\nHATA: {error}")
        raise SystemExit(1) from error

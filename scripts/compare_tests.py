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
    "phase",
    "mem_used_kb",
    "mem_available_kb",
    "load_1m",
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
            "İki Smart TV performans testini "
            "senaryo bazında karşılaştırır."
        )
    )

    parser.add_argument(
        "--baseline",
        type=Path,
        required=True,
        help="Referans olarak kullanılacak ilk CSV dosyası.",
    )

    parser.add_argument(
        "--current",
        type=Path,
        required=True,
        help="Karşılaştırılacak ikinci CSV dosyası.",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Karşılaştırma raporlarının kaydedileceği klasör.",
    )

    parser.add_argument(
        "--prefix",
        default="comparison",
        help="Rapor dosyalarının isim öneki.",
    )

    parser.add_argument(
        "--baseline-name",
        default="Baseline",
        help="İlk testin raporda gösterilecek adı.",
    )

    parser.add_argument(
        "--current-name",
        default="Current",
        help="İkinci testin raporda gösterilecek adı.",
    )

    return parser.parse_args()


def load_test(
    input_file: Path,
    test_name: str,
) -> pd.DataFrame:
    input_file = input_file.expanduser().resolve()

    if not input_file.exists():
        raise FileNotFoundError(
            f"{test_name} dosyası bulunamadı: {input_file}"
        )

    dataframe = pd.read_csv(input_file)

    missing_columns = REQUIRED_COLUMNS - set(dataframe.columns)

    if missing_columns:
        missing_text = ", ".join(sorted(missing_columns))

        raise ValueError(
            f"{test_name} dosyasında eksik sütunlar var: "
            f"{missing_text}"
        )

    if dataframe.empty:
        raise ValueError(
            f"{test_name} dosyasında analiz edilecek veri yok."
        )

    numeric_columns = [
        "mem_used_kb",
        "mem_available_kb",
        "load_1m",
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
            f"Uyarı: {test_name} dosyasındaki "
            f"{invalid_count} bozuk satır çıkarıldı."
        )

        dataframe = dataframe.loc[~invalid_rows].copy()

    if dataframe.empty:
        raise ValueError(
            f"{test_name} dosyasında geçerli veri kalmadı."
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
        maximum_ram_mb=("mem_used_mb", "max"),
        minimum_available_mb=("mem_available_mb", "min"),
        average_load_1m=("load_1m", "mean"),
        maximum_load_1m=("load_1m", "max"),
    )

    ordered_phases = [
        phase
        for phase in PHASE_ORDER
        if phase in summary.index
    ]

    other_phases = [
        phase
        for phase in summary.index
        if phase not in ordered_phases
    ]

    return summary.reindex(
        ordered_phases + other_phases
    ).round(2)


def create_comparison(
    baseline_summary: pd.DataFrame,
    current_summary: pd.DataFrame,
    baseline_name: str,
    current_name: str,
) -> pd.DataFrame:
    baseline = baseline_summary.add_prefix("baseline_")
    current = current_summary.add_prefix("current_")

    comparison = baseline.join(
        current,
        how="outer",
    )

    comparison[
        "average_ram_difference_mb"
    ] = (
        comparison["current_average_ram_mb"]
        - comparison["baseline_average_ram_mb"]
    )

    comparison[
        "maximum_ram_difference_mb"
    ] = (
        comparison["current_maximum_ram_mb"]
        - comparison["baseline_maximum_ram_mb"]
    )

    comparison[
        "available_memory_difference_mb"
    ] = (
        comparison["current_minimum_available_mb"]
        - comparison["baseline_minimum_available_mb"]
    )

    comparison[
        "average_load_difference"
    ] = (
        comparison["current_average_load_1m"]
        - comparison["baseline_average_load_1m"]
    )

    baseline_ram = comparison["baseline_average_ram_mb"]

    comparison[
        "average_ram_difference_percent"
    ] = (
        comparison["average_ram_difference_mb"]
        .div(baseline_ram.where(baseline_ram != 0))
        * 100
    )

    comparison.attrs["baseline_name"] = baseline_name
    comparison.attrs["current_name"] = current_name

    return comparison.round(2)


def create_findings(
    comparison: pd.DataFrame,
    baseline_name: str,
    current_name: str,
) -> list[str]:
    findings = [
        f"Referans test: {baseline_name}",
        f"Karşılaştırılan test: {current_name}",
    ]

    valid_ram_changes = comparison[
        "average_ram_difference_mb"
    ].dropna()

    if valid_ram_changes.empty:
        findings.append(
            "İki test arasında ortak aşama bulunamadı."
        )
        return findings

    biggest_increase_phase = valid_ram_changes.idxmax()
    biggest_increase = float(
        valid_ram_changes.loc[biggest_increase_phase]
    )

    biggest_decrease_phase = valid_ram_changes.idxmin()
    biggest_decrease = float(
        valid_ram_changes.loc[biggest_decrease_phase]
    )

    findings.append(
        "En yüksek ortalama RAM artışı: "
        f"{biggest_increase_phase} "
        f"({biggest_increase:+.2f} MB)"
    )

    findings.append(
        "En yüksek ortalama RAM azalışı: "
        f"{biggest_decrease_phase} "
        f"({biggest_decrease:+.2f} MB)"
    )

    if "video_playback" in comparison.index:
        video_change = comparison.loc[
            "video_playback",
            "average_ram_difference_mb",
        ]

        video_percent = comparison.loc[
            "video_playback",
            "average_ram_difference_percent",
        ]

        if pd.notna(video_change):
            findings.append(
                "Video oynatma ortalama RAM farkı: "
                f"{video_change:+.2f} MB "
                f"({video_percent:+.2f}%)"
            )

    if "after_video" in comparison.index:
        after_change = comparison.loc[
            "after_video",
            "average_ram_difference_mb",
        ]

        if pd.notna(after_change):
            findings.append(
                "Video sonrası ortalama RAM farkı: "
                f"{after_change:+.2f} MB"
            )

    total_absolute_change = float(
        valid_ram_changes.abs().sum()
    )

    if total_absolute_change <= 20:
        findings.append(
            "Sonuç: Testler arasında belirgin bir "
            "ortalama RAM farkı görülmedi."
        )
    else:
        findings.append(
            "Sonuç: Testler arasında senaryo bazında "
            "incelenmesi gereken RAM farklılıkları bulundu."
        )

    return findings


def create_chart(
    comparison: pd.DataFrame,
    output_file: Path,
    baseline_name: str,
    current_name: str,
) -> None:
    chart_data = comparison[
        [
            "baseline_average_ram_mb",
            "current_average_ram_mb",
        ]
    ].copy()

    chart_data.columns = [
        baseline_name,
        current_name,
    ]

    chart_data.dropna(
        how="all"
    ).plot(
        kind="bar",
        figsize=(11, 6),
    )

    plt.title("Average RAM Comparison Between Tests")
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


def main() -> None:
    arguments = parse_arguments()

    output_dir = (
        arguments.output_dir
        .expanduser()
        .resolve()
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    baseline_data = load_test(
        arguments.baseline,
        arguments.baseline_name,
    )

    current_data = load_test(
        arguments.current,
        arguments.current_name,
    )

    baseline_summary = create_summary(baseline_data)
    current_summary = create_summary(current_data)

    comparison = create_comparison(
        baseline_summary=baseline_summary,
        current_summary=current_summary,
        baseline_name=arguments.baseline_name,
        current_name=arguments.current_name,
    )

    findings = create_findings(
        comparison=comparison,
        baseline_name=arguments.baseline_name,
        current_name=arguments.current_name,
    )

    comparison_file = (
        output_dir
        / f"{arguments.prefix}_summary.csv"
    )

    findings_file = (
        output_dir
        / f"{arguments.prefix}_findings.txt"
    )

    chart_file = (
        output_dir
        / f"{arguments.prefix}_average_ram.png"
    )

    comparison.to_csv(comparison_file)

    findings_file.write_text(
        "\n".join(findings) + "\n",
        encoding="utf-8",
    )

    create_chart(
        comparison=comparison,
        output_file=chart_file,
        baseline_name=arguments.baseline_name,
        current_name=arguments.current_name,
    )

    print("\n=== TEST COMPARISON ===\n")
    print(comparison)

    print("\n=== AUTOMATIC FINDINGS ===\n")

    for finding in findings:
        print(f"- {finding}")

    print("\nOluşturulan raporlar:")
    print(comparison_file)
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

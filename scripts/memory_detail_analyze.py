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
    / "memory_detail.csv"
)

DEFAULT_OUTPUT_DIR = PROJECT_DIR / "reports"

REQUIRED_PHASES = {
    "home_screen",
    "video_playback",
    "after_video",
}

REQUIRED_COLUMNS = {
    "phase",
    "mem_free_kb",
    "mem_available_kb",
    "cached_kb",
    "anon_pages_kb",
    "mapped_kb",
    "shmem_kb",
    "slab_kb",
    "sreclaimable_kb",
    "sunreclaim_kb",
    "vmalloc_used_kb",
}

DISPLAY_NAMES = {
    "mem_free_kb": "Free memory",
    "mem_available_kb": "Available memory",
    "cached_kb": "Cache",
    "anon_pages_kb": "Anonymous pages",
    "mapped_kb": "Mapped memory",
    "shmem_kb": "Shared memory",
    "slab_kb": "Slab",
    "sreclaimable_kb": "Reclaimable slab",
    "sunreclaim_kb": "Unreclaimable slab",
    "vmalloc_used_kb": "Vmalloc used",
}


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Smart TV ayrıntılı sistem belleği ölçümlerini "
            "senaryolar arasında karşılaştırır."
        )
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help="Detaylı bellek ölçümlerini içeren CSV dosyası.",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Raporların kaydedileceği klasör.",
    )

    parser.add_argument(
        "--prefix",
        default="memory_detail",
        help="Rapor dosyalarının isim öneki.",
    )

    parser.add_argument(
        "--tolerance",
        type=float,
        default=20.0,
        help=(
            "Video sonrası başlangıç seviyesine dönüş için "
            "kullanılacak MB toleransı."
        ),
    )

    return parser.parse_args()


def load_and_validate(input_file: Path) -> pd.DataFrame:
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
        raise ValueError(
            "CSV dosyasında analiz edilecek bellek ölçümü yok."
        )

    numeric_columns = sorted(
        REQUIRED_COLUMNS - {"phase"}
    )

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

    available_phases = set(dataframe["phase"].unique())
    missing_phases = REQUIRED_PHASES - available_phases

    if missing_phases:
        missing_text = ", ".join(sorted(missing_phases))

        raise ValueError(
            f"Analiz için eksik aşamalar var: {missing_text}"
        )

    return dataframe


def create_phase_summary(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    numeric_columns = [
        column
        for column in dataframe.columns
        if column not in {"phase", "timestamp"}
    ]
    # Her aşamadan birden fazla ölçüm varsa ortalamasını alır.
    summary_kb = dataframe.groupby("phase")[
        numeric_columns
    ].mean()

    phase_order = [
        "home_screen",
        "video_playback",
        "after_video",
    ]

    summary_kb = summary_kb.reindex(phase_order)

    summary_mb = summary_kb / 1024

    summary_mb = summary_mb.rename(
        columns=DISPLAY_NAMES
    )

    return summary_mb.round(2)


def create_difference_report(
    summary: pd.DataFrame,
) -> pd.DataFrame:
    home = summary.loc["home_screen"]
    video = summary.loc["video_playback"]
    after = summary.loc["after_video"]

    available_drop = (
        home["Available memory"]
        - video["Available memory"]
    )

    memory_recovered = (
        after["Available memory"]
        - video["Available memory"]
    )

    remaining_difference = (
        after["Available memory"]
        - home["Available memory"]
    )

    anon_video_change = (
        video["Anonymous pages"]
        - home["Anonymous pages"]
    )

    anon_after_difference = (
        after["Anonymous pages"]
        - home["Anonymous pages"]
    )

    free_memory_drop = (
        home["Free memory"]
        - video["Free memory"]
    )

    if available_drop > 0:
        recovery_ratio = (
            memory_recovered / available_drop
        ) * 100
    else:
        recovery_ratio = 0.0

    return pd.DataFrame(
        {
            "metric": [
                "available_memory_drop_mb",
                "memory_recovered_mb",
                "remaining_difference_mb",
                "recovery_ratio_percent",
                "free_memory_drop_mb",
                "anon_pages_video_change_mb",
                "anon_pages_after_difference_mb",
            ],
            "value": [
                available_drop,
                memory_recovered,
                remaining_difference,
                recovery_ratio,
                free_memory_drop,
                anon_video_change,
                anon_after_difference,
            ],
        }
    ).round(2)


def create_findings(
    differences: pd.DataFrame,
    tolerance_mb: float,
) -> list[str]:
    values = differences.set_index("metric")["value"]

    available_drop = float(
        values["available_memory_drop_mb"]
    )

    memory_recovered = float(
        values["memory_recovered_mb"]
    )

    remaining_difference = float(
        values["remaining_difference_mb"]
    )

    recovery_ratio = float(
        values["recovery_ratio_percent"]
    )

    anon_change = float(
        values["anon_pages_video_change_mb"]
    )

    findings = [
        (
            "Video sırasında kullanılabilir bellek düşüşü: "
            f"{available_drop:.2f} MB"
        ),
        (
            "Video kapatıldıktan sonra geri kazanılan bellek: "
            f"{memory_recovered:.2f} MB"
        ),
        (
            "Video sonrası başlangıç seviyesine göre fark: "
            f"{remaining_difference:+.2f} MB"
        ),
        (
            "Bellek geri kazanım oranı: "
            f"{recovery_ratio:.2f}%"
        ),
        (
            "Video sırasında AnonPages değişimi: "
            f"{anon_change:+.2f} MB"
        ),
    ]

    if abs(remaining_difference) <= tolerance_mb:
        findings.append(
            "Sonuç: Kullanılabilir bellek tolerans aralığında "
            "video öncesi seviyesine dönmüştür."
        )
    elif remaining_difference < -tolerance_mb:
        findings.append(
            "Sonuç: Video kapatıldıktan sonra kullanılabilir "
            "bellek başlangıç seviyesinin altında kalmıştır. "
            "Daha uzun ve tekrarlı test önerilir."
        )
    else:
        findings.append(
            "Sonuç: Video kapatıldıktan sonra kullanılabilir "
            "bellek başlangıç seviyesinin üzerine çıkmıştır."
        )

    if anon_change > 0:
        explained_ratio = (
            anon_change / available_drop * 100
            if available_drop > 0
            else 0
        )

        findings.append(
            "Kullanılabilir bellek düşüşünün AnonPages ile "
            f"açıklanabilen yaklaşık oranı: {explained_ratio:.2f}%"
        )

    return findings


def create_comparison_chart(
    summary: pd.DataFrame,
    output_file: Path,
) -> None:
    chart_columns = [
        "Available memory",
        "Free memory",
        "Anonymous pages",
        "Cache",
        "Mapped memory",
        "Shared memory",
    ]

    summary[chart_columns].plot(
        kind="bar",
        figsize=(12, 7),
    )

    plt.title("Detailed Memory Comparison by Scenario")
    plt.xlabel("Scenario")
    plt.ylabel("Memory (MB)")
    plt.xticks(rotation=0)
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        output_file,
        dpi=150,
    )

    plt.close()


def create_delta_chart(
    summary: pd.DataFrame,
    output_file: Path,
) -> None:
    home = summary.loc["home_screen"]

    delta_data = pd.DataFrame(
        {
            "video_playback": (
                summary.loc["video_playback"] - home
            ),
            "after_video": (
                summary.loc["after_video"] - home
            ),
        }
    )

    delta_data.plot(
        kind="bar",
        figsize=(12, 7),
    )

    plt.axhline(
        y=0,
        linewidth=1,
    )

    plt.title("Memory Changes Compared with Home Screen")
    plt.xlabel("Memory metric")
    plt.ylabel("Difference (MB)")
    plt.xticks(rotation=35, ha="right")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        output_file,
        dpi=150,
    )

    plt.close()


def main() -> None:
    arguments = parse_arguments()

    if arguments.tolerance < 0:
        raise ValueError(
            "--tolerance değeri negatif olamaz."
        )

    input_file = arguments.input.expanduser().resolve()
    output_dir = arguments.output_dir.expanduser().resolve()

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    dataframe = load_and_validate(input_file)
    summary = create_phase_summary(dataframe)

    differences = create_difference_report(summary)

    findings = create_findings(
        differences=differences,
        tolerance_mb=arguments.tolerance,
    )

    summary_file = (
        output_dir
        / f"{arguments.prefix}_summary_mb.csv"
    )

    differences_file = (
        output_dir
        / f"{arguments.prefix}_differences.csv"
    )

    findings_file = (
        output_dir
        / f"{arguments.prefix}_findings.txt"
    )

    comparison_chart = (
        output_dir
        / f"{arguments.prefix}_comparison.png"
    )

    delta_chart = (
        output_dir
        / f"{arguments.prefix}_changes.png"
    )

    summary.to_csv(summary_file)

    differences.to_csv(
        differences_file,
        index=False,
    )

    findings_file.write_text(
        "\n".join(findings) + "\n",
        encoding="utf-8",
    )

    create_comparison_chart(
        summary=summary,
        output_file=comparison_chart,
    )

    create_delta_chart(
        summary=summary,
        output_file=delta_chart,
    )

    print("\n=== DETAILED MEMORY ANALYSIS ===\n")
    print(summary)

    print("\n=== AUTOMATIC FINDINGS ===\n")

    for finding in findings:
        print(f"- {finding}")

    print("\nOluşturulan raporlar:")
    print(summary_file)
    print(differences_file)
    print(findings_file)
    print(comparison_chart)
    print(delta_chart)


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

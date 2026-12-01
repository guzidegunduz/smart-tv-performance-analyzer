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
    / "process_snapshots.csv"
)

DEFAULT_OUTPUT_DIR = PROJECT_DIR / "reports"

REQUIRED_COLUMNS = {
    "timestamp",
    "phase",
    "pid",
    "process_name",
    "rss_kb",
}

PHASES = [
    "home_screen",
    "video_playback",
    "after_video",
]


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Smart TV proseslerinin RAM kullanımını "
            "senaryolar arasında karşılaştırır."
        )
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help="Proses ölçümlerini içeren CSV dosyası.",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Raporların kaydedileceği klasör.",
    )

    parser.add_argument(
        "--prefix",
        default="process",
        help="Rapor dosyalarının isim öneki.",
    )

    parser.add_argument(
        "--top",
        type=int,
        default=10,
        help="Grafikte gösterilecek proses sayısı.",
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
        raise ValueError("CSV dosyasında proses ölçümü yok.")

    dataframe["rss_kb"] = pd.to_numeric(
        dataframe["rss_kb"],
        errors="coerce",
    )

    invalid_rows = dataframe["rss_kb"].isna()

    if invalid_rows.any():
        invalid_count = int(invalid_rows.sum())

        print(
            f"Uyarı: {invalid_count} bozuk proses satırı "
            "analizden çıkarıldı."
        )

        dataframe = dataframe.loc[~invalid_rows].copy()

    if dataframe.empty:
        raise ValueError(
            "Bozuk satırlar çıkarıldıktan sonra veri kalmadı."
        )

    dataframe["rss_mb"] = dataframe["rss_kb"] / 1024

    return dataframe


def create_process_summary(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    # Aynı isimde birden fazla proses varsa RAM değerlerini topla.
    grouped = (
        dataframe
        .groupby(["phase", "process_name"], as_index=False)
        ["rss_mb"]
        .sum()
    )

    pivot = grouped.pivot(
        index="process_name",
        columns="phase",
        values="rss_mb",
    ).fillna(0)

    for phase in PHASES:
        if phase not in pivot.columns:
            pivot[phase] = 0.0

    pivot["video_change_mb"] = (
        pivot["video_playback"]
        - pivot["home_screen"]
    )

    pivot["remaining_after_video_mb"] = (
        pivot["after_video"]
        - pivot["home_screen"]
    )

    pivot["recovered_after_video_mb"] = (
        pivot["video_playback"]
        - pivot["after_video"]
    )

    pivot = pivot[
        [
            "home_screen",
            "video_playback",
            "after_video",
            "video_change_mb",
            "recovered_after_video_mb",
            "remaining_after_video_mb",
        ]
    ]

    return pivot.sort_values(
        "video_change_mb",
        ascending=False,
    ).round(2)


def create_findings(
    summary: pd.DataFrame,
    top_count: int,
) -> list[str]:
    findings: list[str] = []

    increases = summary[
        summary["video_change_mb"] > 0
    ].head(top_count)

    decreases = summary[
        summary["video_change_mb"] < 0
    ].sort_values("video_change_mb").head(top_count)

    if increases.empty:
        findings.append(
            "Video sırasında RSS değeri artan bir proses "
            "tespit edilmedi."
        )
    else:
        findings.append(
            "Video sırasında en fazla RAM artışı gösteren prosesler:"
        )

        for process_name, row in increases.iterrows():
            findings.append(
                f"{process_name}: "
                f"{row['video_change_mb']:+.2f} MB"
            )

    if not decreases.empty:
        findings.append(
            "Video sırasında RAM kullanımı azalan prosesler:"
        )

        for process_name, row in decreases.iterrows():
            findings.append(
                f"{process_name}: "
                f"{row['video_change_mb']:+.2f} MB"
            )

    process_change_total = float(
        summary["video_change_mb"].sum()
    )

    findings.append(
        "Ölçülen proseslerin toplam video RAM değişimi: "
        f"{process_change_total:+.2f} MB"
    )

    if process_change_total < 50:
        findings.append(
            "Toplam sistem RAM değişimi proses RSS artışıyla "
            "tam olarak açıklanamıyor. Kernel, sürücü, paylaşımlı "
            "bellek veya donanım buffer alanları ayrıca incelenmelidir."
        )

    return findings


def create_change_chart(
    summary: pd.DataFrame,
    output_file: Path,
    top_count: int,
) -> None:
    chart_data = summary.reindex(
        summary["video_change_mb"]
        .abs()
        .sort_values(ascending=False)
        .head(top_count)
        .index
    )

    chart_data["video_change_mb"].sort_values().plot(
        kind="barh",
        figsize=(10, 6),
    )

    plt.title("Process RAM Change During Video Playback")
    plt.xlabel("RAM change (MB)")
    plt.ylabel("Process")
    plt.grid(axis="x", alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        output_file,
        dpi=150,
    )

    plt.close()


def main() -> None:
    arguments = parse_arguments()

    if arguments.top < 1:
        raise ValueError("--top değeri en az 1 olmalıdır.")

    input_file = arguments.input.expanduser().resolve()
    output_dir = arguments.output_dir.expanduser().resolve()

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    dataframe = load_and_validate(input_file)
    summary = create_process_summary(dataframe)

    findings = create_findings(
        summary=summary,
        top_count=arguments.top,
    )

    summary_file = (
        output_dir
        / f"{arguments.prefix}_memory_analysis.csv"
    )

    findings_file = (
        output_dir
        / f"{arguments.prefix}_findings.txt"
    )

    chart_file = (
        output_dir
        / f"{arguments.prefix}_video_change.png"
    )

    summary.to_csv(summary_file)

    findings_file.write_text(
        "\n".join(findings) + "\n",
        encoding="utf-8",
    )

    create_change_chart(
        summary=summary,
        output_file=chart_file,
        top_count=arguments.top,
    )

    print("\n=== PROCESS MEMORY ANALYSIS ===\n")
    print(summary)

    print("\n=== AUTOMATIC FINDINGS ===\n")

    for finding in findings:
        print(f"- {finding}")

    print("\nOluşturulan raporlar:")
    print(summary_file)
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

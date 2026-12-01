from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parent.parent

SYSTEM_COLUMNS = [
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
]

PROCESS_COLUMNS = [
    "timestamp",
    "phase",
    "pid",
    "process_name",
    "rss_kb",
]


SYSTEM_PATTERN = re.compile(
    r"PERFCSV,"
    r"(?P<timestamp>\d{4}-\d{2}-\d{2}_\d{2}:\d{2}:\d{2}),"
    r"(?P<phase>[A-Za-z0-9_-]+),"
    r"(?P<mem_total_kb>\d+),"
    r"(?P<mem_free_kb>\d+),"
    r"(?P<mem_available_kb>\d+),"
    r"(?P<mem_used_kb>\d+),"
    r"(?P<buffers_kb>\d+),"
    r"(?P<cached_kb>\d+),"
    r"(?P<load_1m>-?\d+(?:\.\d+)?),"
    r"(?P<load_5m>-?\d+(?:\.\d+)?),"
    r"(?P<load_15m>-?\d+(?:\.\d+)?)"
)

PROCESS_PATTERN = re.compile(
    r"PROCCSV,"
    r"(?P<timestamp>\d{4}-\d{2}-\d{2}_\d{2}:\d{2}:\d{2}),"
    r"(?P<phase>[A-Za-z0-9_-]+),"
    r"(?P<pid>\d+),"
    r"(?P<process_name>[A-Za-z0-9_.:+-]+),"
    r"(?P<rss_kb>\d+)"
)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Picocom oturum kayıtlarındaki PERFCSV veya "
            "PROCCSV satırlarını temiz CSV dosyasına dönüştürür."
        )
    )

    parser.add_argument(
        "mode",
        choices=["system", "process"],
        help=(
            "system: PERFCSV sistem ölçümleri, "
            "process: PROCCSV proses ölçümleri."
        ),
    )

    parser.add_argument(
        "--input-log",
        type=Path,
        required=True,
        help="Okunacak ham picocom/script log dosyası.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Oluşturulacak temiz CSV dosyası.",
    )

    parser.add_argument(
        "--phases",
        nargs="+",
        help=(
            "Yalnızca seçilen aşamaları aktarır. "
            "Örnek: --phases home_screen browser"
        ),
    )

    parser.add_argument(
        "--append",
        action="store_true",
        help=(
            "Çıktı dosyası varsa yeni ölçümleri mevcut "
            "verilerin sonuna ekler."
        ),
    )

    return parser.parse_args()


def read_log(input_log: Path) -> str:
    input_log = input_log.expanduser().resolve()

    if not input_log.exists():
        raise FileNotFoundError(
            f"Log dosyası bulunamadı: {input_log}"
        )

    return input_log.read_text(
        encoding="utf-8",
        errors="ignore",
    )


def extract_system_rows(log_text: str) -> pd.DataFrame:
    rows = [
        match.groupdict()
        for match in SYSTEM_PATTERN.finditer(log_text)
    ]

    dataframe = pd.DataFrame(
        rows,
        columns=SYSTEM_COLUMNS,
    )

    if dataframe.empty:
        return dataframe

    integer_columns = [
        "mem_total_kb",
        "mem_free_kb",
        "mem_available_kb",
        "mem_used_kb",
        "buffers_kb",
        "cached_kb",
    ]

    float_columns = [
        "load_1m",
        "load_5m",
        "load_15m",
    ]

    for column in integer_columns:
        dataframe[column] = pd.to_numeric(
            dataframe[column],
            errors="coerce",
        ).astype("Int64")

    for column in float_columns:
        dataframe[column] = pd.to_numeric(
            dataframe[column],
            errors="coerce",
        )

    return dataframe


def extract_process_rows(log_text: str) -> pd.DataFrame:
    rows = [
        match.groupdict()
        for match in PROCESS_PATTERN.finditer(log_text)
    ]

    dataframe = pd.DataFrame(
        rows,
        columns=PROCESS_COLUMNS,
    )

    if dataframe.empty:
        return dataframe

    dataframe["pid"] = pd.to_numeric(
        dataframe["pid"],
        errors="coerce",
    ).astype("Int64")

    dataframe["rss_kb"] = pd.to_numeric(
        dataframe["rss_kb"],
        errors="coerce",
    ).astype("Int64")

    return dataframe


def filter_phases(
    dataframe: pd.DataFrame,
    phases: list[str] | None,
) -> pd.DataFrame:
    if not phases or dataframe.empty:
        return dataframe

    requested_phases = set(phases)

    filtered = dataframe[
        dataframe["phase"].isin(requested_phases)
    ].copy()

    missing_phases = requested_phases - set(
        filtered["phase"].unique()
    )

    if missing_phases:
        print(
            "Uyarı: Log içinde bulunamayan aşamalar: "
            + ", ".join(sorted(missing_phases))
        )

    return filtered


def append_existing_data(
    dataframe: pd.DataFrame,
    output_file: Path,
    columns: list[str],
) -> pd.DataFrame:
    if not output_file.exists():
        return dataframe

    existing = pd.read_csv(output_file)

    missing_columns = set(columns) - set(existing.columns)

    if missing_columns:
        raise ValueError(
            "Mevcut çıktı dosyasının sütunları uyumsuz: "
            + ", ".join(sorted(missing_columns))
        )

    existing = existing[columns]

    return pd.concat(
        [existing, dataframe],
        ignore_index=True,
    )


def clean_dataframe(
    dataframe: pd.DataFrame,
    columns: list[str],
) -> pd.DataFrame:
    if dataframe.empty:
        return dataframe

    dataframe = dataframe.dropna().copy()
    dataframe = dataframe[columns]

    dataframe = dataframe.drop_duplicates()

    dataframe["_parsed_timestamp"] = pd.to_datetime(
        dataframe["timestamp"],
        format="%Y-%m-%d_%H:%M:%S",
        errors="coerce",
    )

    dataframe = dataframe.dropna(
        subset=["_parsed_timestamp"]
    )

    dataframe = dataframe.sort_values(
        ["_parsed_timestamp", "phase"]
    )

    dataframe = dataframe.drop(
        columns="_parsed_timestamp"
    )

    return dataframe.reset_index(drop=True)


def print_summary(dataframe: pd.DataFrame) -> None:
    print("\n=== İÇE AKTARMA ÖZETİ ===\n")
    print(f"Toplam temiz ölçüm: {len(dataframe)}")

    if dataframe.empty:
        return

    phase_counts = (
        dataframe["phase"]
        .value_counts()
        .sort_index()
    )

    print("\nAşamalara göre ölçüm sayıları:")

    for phase, count in phase_counts.items():
        print(f"- {phase}: {count}")


def main() -> None:
    arguments = parse_arguments()

    input_log = arguments.input_log.expanduser().resolve()
    output_file = arguments.output.expanduser().resolve()

    log_text = read_log(input_log)

    if arguments.mode == "system":
        dataframe = extract_system_rows(log_text)
        columns = SYSTEM_COLUMNS
    else:
        dataframe = extract_process_rows(log_text)
        columns = PROCESS_COLUMNS

    dataframe = filter_phases(
        dataframe,
        arguments.phases,
    )

    if dataframe.empty:
        raise ValueError(
            "Log içinde istenen biçimde geçerli ölçüm bulunamadı."
        )

    if arguments.append:
        dataframe = append_existing_data(
            dataframe=dataframe,
            output_file=output_file,
            columns=columns,
        )

    dataframe = clean_dataframe(
        dataframe=dataframe,
        columns=columns,
    )

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    dataframe.to_csv(
        output_file,
        index=False,
    )

    print_summary(dataframe)

    print("\nTemiz CSV oluşturuldu:")
    print(output_file)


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

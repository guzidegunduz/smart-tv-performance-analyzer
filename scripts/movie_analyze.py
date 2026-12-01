#!/usr/bin/env python3

import argparse
import csv
import html
import json
import math
import shutil

from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean

import matplotlib.pyplot as plt


SYSTEM_PHASES = (
    "movie_baseline",
    "movie_playback",
    "after_movie",
)

PHASE_LABELS = {
    "movie_baseline": "Film Öncesi",
    "movie_playback": "Film Oynatma",
    "after_movie": "Film Sonrası",
}


# ============================================================
# ARGUMENTS
# ============================================================

def parse_arguments():

    parser = argparse.ArgumentParser(
        description=(
            "Uzun süreli Smart TV film testlerini analiz eder."
        )
    )

    parser.add_argument(
        "--system-input",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--process-input",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--detail-input",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--metadata-input",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--run-name",
        required=True,
    )

    return parser.parse_args()


# ============================================================
# HELPERS
# ============================================================

def read_csv(path):

    if not path.exists():
        return []

    with path.open(
        "r",
        encoding="utf-8",
        errors="ignore",
        newline="",
    ) as file:

        return list(
            csv.DictReader(file)
        )


def safe_float(value):

    try:
        return float(value)

    except (
        ValueError,
        TypeError,
    ):
        return None


def safe_mean(values):

    clean = [
        value
        for value in values
        if value is not None
    ]

    if not clean:
        return None

    return mean(clean)


def safe_max(values):

    clean = [
        value
        for value in values
        if value is not None
    ]

    if not clean:
        return None

    return max(clean)


def safe_min(values):

    clean = [
        value
        for value in values
        if value is not None
    ]

    if not clean:
        return None

    return min(clean)


def percent_change(
    baseline,
    current,
):

    if (
        baseline is None
        or current is None
        or baseline == 0
    ):
        return None

    return (
        (current - baseline)
        / abs(baseline)
        * 100
    )


def format_number(
    value,
    digits=1,
):

    if value is None:
        return "—"

    return f"{value:.{digits}f}"


def parse_timestamp(value):

    for date_format in (
        "%Y-%m-%d_%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
    ):

        try:

            return datetime.strptime(
                value,
                date_format,
            )

        except ValueError:
            continue

    return None


def write_csv(
    path,
    fieldnames,
    rows,
):

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
        )

        writer.writeheader()
        writer.writerows(rows)


# ============================================================
# SYSTEM ANALYSIS
# ============================================================

def analyze_system(
    rows,
):

    grouped = {
        phase: []
        for phase in SYSTEM_PHASES
    }

    for row in rows:

        phase = row.get(
            "phase",
            "",
        )

        if phase in grouped:
            grouped[phase].append(row)

    summaries = {}

    for phase in SYSTEM_PHASES:

        phase_rows = grouped[
            phase
        ]

        ram_values = [
            (
                safe_float(
                    row.get(
                        "mem_used_kb"
                    )
                )
                / 1024
            )
            for row in phase_rows
            if safe_float(
                row.get(
                    "mem_used_kb"
                )
            ) is not None
        ]

        load_values = [
            safe_float(
                row.get(
                    "load_1m"
                )
            )
            for row in phase_rows
        ]

        summaries[
            phase
        ] = {
            "count": len(
                phase_rows
            ),
            "avg_ram_mb": (
                safe_mean(
                    ram_values
                )
            ),
            "max_ram_mb": (
                safe_max(
                    ram_values
                )
            ),
            "min_ram_mb": (
                safe_min(
                    ram_values
                )
            ),
            "avg_load_1m": (
                safe_mean(
                    load_values
                )
            ),
            "max_load_1m": (
                safe_max(
                    load_values
                )
            ),
        }

    return summaries


# ============================================================
# PROCESS ANALYSIS
# ============================================================

def analyze_processes(
    rows,
):

    grouped = defaultdict(
        lambda: defaultdict(list)
    )

    for row in rows:

        phase = row.get(
            "phase",
            "",
        )

        name = row.get(
            "process_name",
            "",
        ).strip()

        rss_kb = safe_float(
            row.get(
                "rss_kb"
            )
        )

        if (
            phase not in SYSTEM_PHASES
            or not name
            or rss_kb is None
        ):
            continue

        grouped[
            name
        ][
            phase
        ].append(
            rss_kb / 1024
        )

    results = []

    for process_name in sorted(
        grouped
    ):

        phase_data = grouped[
            process_name
        ]

        baseline = safe_mean(
            phase_data[
                "movie_baseline"
            ]
        )

        movie = safe_mean(
            phase_data[
                "movie_playback"
            ]
        )

        movie_max = safe_max(
            phase_data[
                "movie_playback"
            ]
        )

        after = safe_mean(
            phase_data[
                "after_movie"
            ]
        )

        movie_change = None

        if (
            baseline is not None
            and movie is not None
        ):

            movie_change = (
                movie
                - baseline
            )

        after_gap = None

        if (
            baseline is not None
            and after is not None
        ):

            after_gap = (
                after
                - baseline
            )

        if (
            baseline is None
            and movie is not None
        ):

            status = (
                "Film sırasında görüldü"
            )

        elif movie is None:

            status = (
                "Film sırasında görülmedi"
            )

        elif movie_change is None:

            status = "Veri yetersiz"

        elif movie_change > 0.5:

            status = "Artış"

        elif movie_change < -0.5:

            status = "Azalış"

        else:

            status = "Stabil"

        results.append(
            {
                "process_name": (
                    process_name
                ),
                "baseline_avg_mb": (
                    baseline
                ),
                "movie_avg_mb": movie,
                "movie_max_mb": (
                    movie_max
                ),
                "after_avg_mb": after,
                "movie_change_mb": (
                    movie_change
                ),
                "after_gap_mb": (
                    after_gap
                ),
                "status": status,
            }
        )

    results.sort(
        key=lambda item: (
            item["movie_change_mb"]
            if item["movie_change_mb"]
            is not None
            else float("-inf")
        ),
        reverse=True,
    )

    return results


# ============================================================
# MEMORY DETAIL
# ============================================================

def analyze_memory_detail(
    rows,
):

    numeric_columns = (
        "mem_free_kb",
        "mem_available_kb",
        "cached_kb",
        "unevictable_kb",
        "swap_free_kb",
        "anon_pages_kb",
        "mapped_kb",
        "shmem_kb",
        "slab_kb",
        "sreclaimable_kb",
        "sunreclaim_kb",
        "vmalloc_used_kb",
    )

    grouped = {
        phase: []
        for phase in SYSTEM_PHASES
    }

    for row in rows:

        phase = row.get(
            "phase",
            "",
        )

        if phase in grouped:
            grouped[phase].append(
                row
            )

    output = []

    for phase in SYSTEM_PHASES:

        item = {
            "phase": phase,
        }

        for column in numeric_columns:

            values = [
                safe_float(
                    row.get(
                        column
                    )
                )
                for row in grouped[
                    phase
                ]
            ]

            average = safe_mean(
                values
            )

            item[
                column.replace(
                    "_kb",
                    "_avg_mb",
                )
            ] = (
                average / 1024
                if average is not None
                else None
            )

        output.append(
            item
        )

    return output


# ============================================================
# QUALITY ANALYSIS
# ============================================================

def analyze_quality(
    rows,
    metadata,
    detail_rows=None,
):
    """
    Film testinin veri kalitesini değerlendirir.

    Toplam puan:
    - Aşama varlığı: 30
    - Ana sistem ölçüm tamlığı: 20
    - Memory detail tamlığı: 5
    - Sayısal veri: 15
    - Zaman damgası: 10
    - Örnekleme düzeni: 15
    - Tekrarsız veri: 5
    """

    if detail_rows is None:
        detail_rows = []

    expected = metadata.get(
        "expected_phase_samples",
        {},
    )

    if not isinstance(
        expected,
        dict,
    ):
        expected = {}

    expected = {
        str(phase): int(count)
        for phase, count in (
            expected.items()
        )
    }

    if not expected:
        expected = {
            "movie_baseline": 12,
            "movie_playback": 12,
            "after_movie": 12,
        }

    # Memory detail yapısında baseline ve after
    # aşamalarından birer snapshot alınır.
    detail_expected = {
        "movie_baseline": 1,
        "movie_playback": expected.get(
            "movie_playback",
            12,
        ),
        "after_movie": 1,
    }

    phase_counts = defaultdict(int)
    detail_phase_counts = defaultdict(int)

    invalid_numeric = 0
    invalid_timestamp = 0

    timestamps_by_phase = defaultdict(
        list
    )

    seen_rows = set()
    duplicate_count = 0

    # ========================================================
    # ANA SİSTEM VERİLERİ
    # ========================================================

    for row in rows:

        phase = row.get(
            "phase",
            "",
        )

        phase_counts[
            phase
        ] += 1

        numeric_ok = True

        for column in (
            "mem_used_kb",
            "mem_available_kb",
            "load_1m",
        ):

            if safe_float(
                row.get(
                    column
                )
            ) is None:

                numeric_ok = False
                break

        if not numeric_ok:
            invalid_numeric += 1

        timestamp_text = row.get(
            "timestamp",
            "",
        )

        parsed = parse_timestamp(
            timestamp_text
        )

        if parsed is None:

            invalid_timestamp += 1

        else:

            timestamps_by_phase[
                phase
            ].append(
                parsed
            )

        duplicate_key = (
            phase,
            timestamp_text,
        )

        if duplicate_key in seen_rows:
            duplicate_count += 1

        seen_rows.add(
            duplicate_key
        )

    # ========================================================
    # MEMORY DETAIL SAYILARI
    # ========================================================

    for row in detail_rows:

        phase = row.get(
            "phase",
            "",
        )

        if phase in detail_expected:

            detail_phase_counts[
                phase
            ] += 1

    # ========================================================
    # PHASE SCORE - 30
    # ========================================================

    phase_ratio = (
        sum(
            1
            for phase in expected
            if phase_counts[
                phase
            ] > 0
        )
        / len(expected)
        if expected
        else 0
    )

    phase_score = (
        30
        * phase_ratio
    )

    # ========================================================
    # SYSTEM SAMPLE SCORE - 20
    # ========================================================

    sample_ratios = []

    for phase, target in (
        expected.items()
    ):

        if target <= 0:
            continue

        sample_ratios.append(
            min(
                phase_counts[
                    phase
                ]
                / target,
                1.0,
            )
        )

    sample_ratio = (
        mean(
            sample_ratios
        )
        if sample_ratios
        else 0
    )

    sample_score = (
        20
        * sample_ratio
    )

    # ========================================================
    # MEMORY DETAIL SCORE - 5
    # ========================================================

    detail_ratios = []

    for phase, target in (
        detail_expected.items()
    ):

        if target <= 0:
            continue

        detail_ratios.append(
            min(
                detail_phase_counts[
                    phase
                ]
                / target,
                1.0,
            )
        )

    detail_ratio = (
        mean(
            detail_ratios
        )
        if detail_ratios
        else 0
    )

    detail_score = (
        5
        * detail_ratio
    )

    # ========================================================
    # NUMERIC SCORE - 15
    # ========================================================

    total_rows = len(
        rows
    )

    numeric_score = (
        15
        * (
            (
                total_rows
                - invalid_numeric
            )
            / total_rows
        )
        if total_rows
        else 0
    )

    # ========================================================
    # TIMESTAMP SCORE - 10
    # ========================================================

    timestamp_score = (
        10
        * (
            (
                total_rows
                - invalid_timestamp
            )
            / total_rows
        )
        if total_rows
        else 0
    )

    # ========================================================
    # INTERVAL SCORE - 15
    # ========================================================

    measurement_interval = int(
        metadata.get(
            "measurement_interval_seconds",
            5,
        )
    )

    movie_interval = int(
        metadata.get(
            "snapshot_interval_minutes",
            5,
        )
    ) * 60

    valid_intervals = 0
    total_intervals = 0

    for phase, timestamps in (
        timestamps_by_phase.items()
    ):

        timestamps.sort()

        if phase == "movie_playback":

            expected_interval = (
                movie_interval
            )

            tolerance = max(
                15,
                expected_interval
                * 0.20,
            )

        else:

            expected_interval = (
                measurement_interval
            )

            tolerance = max(
                2,
                expected_interval
                * 0.40,
            )

        for previous, current in zip(
            timestamps,
            timestamps[1:],
        ):

            delta = (
                current - previous
            ).total_seconds()

            total_intervals += 1

            if (
                expected_interval
                - tolerance
                <= delta
                <= expected_interval
                + tolerance
            ):
                valid_intervals += 1

    interval_ratio = (
        valid_intervals
        / total_intervals
        if total_intervals
        else 0
    )

    interval_score = (
        15
        * interval_ratio
    )

    # ========================================================
    # DUPLICATE SCORE - 5
    # ========================================================

    duplicate_score = (
        5
        if duplicate_count == 0
        else max(
            0,
            5
            * (
                1
                - duplicate_count
                / max(
                    total_rows,
                    1,
                )
            ),
        )
    )

    # ========================================================
    # TOTAL
    # ========================================================

    total_score = (
        phase_score
        + sample_score
        + detail_score
        + numeric_score
        + timestamp_score
        + interval_score
        + duplicate_score
    )

    if total_score >= 90:

        grade = "A"
        grade_text = (
            "Yüksek güvenilirlik"
        )

    elif total_score >= 75:

        grade = "B"
        grade_text = (
            "İyi güvenilirlik"
        )

    elif total_score >= 60:

        grade = "C"
        grade_text = (
            "Sınırlı güvenilirlik"
        )

    else:

        grade = "D"
        grade_text = (
            "Güvenilirliği düşük test"
        )

    components = [
        {
            "component":
                "Film test aşamaları",
            "score": round(
                phase_score,
                2,
            ),
            "maximum": 30,
        },
        {
            "component":
                "Ana ölçüm sayısı",
            "score": round(
                sample_score,
                2,
            ),
            "maximum": 20,
        },
        {
            "component":
                "Bellek detay tamlığı",
            "score": round(
                detail_score,
                2,
            ),
            "maximum": 5,
        },
        {
            "component":
                "Sayısal veri",
            "score": round(
                numeric_score,
                2,
            ),
            "maximum": 15,
        },
        {
            "component":
                "Zaman damgası",
            "score": round(
                timestamp_score,
                2,
            ),
            "maximum": 10,
        },
        {
            "component":
                "Örnekleme düzeni",
            "score": round(
                interval_score,
                2,
            ),
            "maximum": 15,
        },
        {
            "component":
                "Tekrarsız veri",
            "score": round(
                duplicate_score,
                2,
            ),
            "maximum": 5,
        },
    ]

    return {
        "score": total_score,
        "grade": grade,
        "grade_text": grade_text,
        "components": components,
        "expected": expected,
        "phase_counts": dict(
            phase_counts
        ),
        "detail_expected":
            detail_expected,
        "detail_phase_counts": dict(
            detail_phase_counts
        ),
        "detail_ratio":
            detail_ratio,
        "invalid_numeric":
            invalid_numeric,
        "invalid_timestamp":
            invalid_timestamp,
        "interval_ratio":
            interval_ratio,
        "duplicate_count":
            duplicate_count,
    }


def create_ram_graph(
    rows,
    output_file,
):

    points = []

    for row in rows:

        timestamp = parse_timestamp(
            row.get(
                "timestamp",
                "",
            )
        )

        mem_used = safe_float(
            row.get(
                "mem_used_kb"
            )
        )

        phase = row.get(
            "phase",
            "",
        )

        if (
            timestamp is None
            or mem_used is None
        ):
            continue

        points.append(
            (
                timestamp,
                mem_used / 1024,
                phase,
            )
        )

    if not points:
        return False

    points.sort(
        key=lambda item: item[0]
    )

    start = points[0][0]

    x_values = [
        (
            point[0] - start
        ).total_seconds()
        / 60
        for point in points
    ]

    y_values = [
        point[1]
        for point in points
    ]

    figure = plt.figure(
        figsize=(10, 5)
    )

    axis = figure.add_subplot(
        111
    )

    axis.plot(
        x_values,
        y_values,
        marker="o",
        linewidth=1.8,
    )

    axis.set_title(
        "Long-duration Movie Test - RAM Timeline"
    )

    axis.set_xlabel(
        "Elapsed Time (minutes)"
    )

    axis.set_ylabel(
        "Used RAM (MB)"
    )

    axis.grid(
        True,
        alpha=0.25,
    )

    figure.tight_layout()

    figure.savefig(
        output_file,
        dpi=140,
    )

    plt.close(
        figure
    )

    return True


def create_process_graph(
    process_results,
    output_file,
):

    changes = [
        item
        for item in process_results
        if (
            item[
                "movie_change_mb"
            ]
            is not None
            and item[
                "movie_change_mb"
            ] > 0
        )
    ][:10]

    if not changes:
        return False

    names = [
        item[
            "process_name"
        ]
        for item in reversed(
            changes
        )
    ]

    values = [
        item[
            "movie_change_mb"
        ]
        for item in reversed(
            changes
        )
    ]

    figure = plt.figure(
        figsize=(10, 5)
    )

    axis = figure.add_subplot(
        111
    )

    axis.barh(
        names,
        values,
    )

    axis.set_title(
        "Largest Process RSS Increases During Movie Playback"
    )

    axis.set_xlabel(
        "RSS Change (MB)"
    )

    axis.grid(
        True,
        axis="x",
        alpha=0.25,
    )

    figure.tight_layout()

    figure.savefig(
        output_file,
        dpi=140,
    )

    plt.close(
        figure
    )

    return True


def create_quality_graph(
    components,
    output_file,
):

    names = [
        item["component"]
        for item in components
    ]

    scores = [
        item["score"]
        for item in components
    ]

    maximums = [
        item["maximum"]
        for item in components
    ]

    figure = plt.figure(
        figsize=(9, 4.5)
    )

    axis = figure.add_subplot(
        111
    )

    x_values = list(
        range(
            len(names)
        )
    )

    axis.bar(
        x_values,
        maximums,
        alpha=0.25,
    )

    axis.bar(
        x_values,
        scores,
    )

    axis.set_xticks(
        x_values
    )

    axis.set_xticklabels(
        names,
        rotation=25,
        ha="right",
    )

    axis.set_ylabel(
        "Score"
    )

    axis.set_title(
        "Movie Test Data Quality"
    )

    figure.tight_layout()

    figure.savefig(
        output_file,
        dpi=140,
    )

    plt.close(
        figure
    )


# ============================================================
# MOVIE TIMELINE ANALYSIS
# ============================================================

def analyze_movie_timeline(
    system_rows,
    process_input,
    detail_rows,
):
    """
    Film sırasında:
    - belirgin RAM sıçramalarını,
    - sonraki snapshotta toparlanmayı,
    - eş zamanlı proses RSS değişimini,
    - sürekli yükselen RAM eğilimini

    inceler.

    Sonuçlar memory leak kanıtı olarak yorumlanmaz.
    """

    movie_rows = [
        row
        for row in system_rows
        if row.get("phase") == "movie_playback"
    ]

    movie_rows.sort(
        key=lambda row: (
            parse_timestamp(
                row.get(
                    "timestamp",
                    "",
                )
            )
            or datetime.min
        )
    )

    points = []

    for row in movie_rows:

        ram_kb = safe_float(
            row.get(
                "mem_used_kb"
            )
        )

        timestamp = parse_timestamp(
            row.get(
                "timestamp",
                "",
            )
        )

        if (
            ram_kb is None
            or timestamp is None
        ):
            continue

        points.append(
            {
                "timestamp": timestamp,
                "ram_mb": ram_kb / 1024,
            }
        )

    findings = []

    result = {
        "findings": findings,
        "spike": None,
        "sustained_growth": False,
        "memory_detail_change": None,
    }

    if len(points) < 2:

        findings.append(
            (
                "Zaman çizelgesi eğilimini "
                "değerlendirmek için yeterli "
                "film snapshotı bulunamadı."
            )
        )

        return result

    ram_values = [
        point["ram_mb"]
        for point in points
    ]

    sorted_ram = sorted(
        ram_values
    )

    middle = len(sorted_ram) // 2

    if len(sorted_ram) % 2:

        median_ram = (
            sorted_ram[middle]
        )

    else:

        median_ram = (
            sorted_ram[middle - 1]
            + sorted_ram[middle]
        ) / 2

    # En az 50 MB veya film medyanının %5'i.
    # Küçük normal dalgalanmalar spike sayılmaz.
    spike_threshold = max(
        50.0,
        median_ram * 0.05,
    )

    spike_candidates = []

    for index in range(
        1,
        len(points),
    ):

        previous = points[
            index - 1
        ]

        current = points[
            index
        ]

        rise = (
            current["ram_mb"]
            - previous["ram_mb"]
        )

        if rise >= spike_threshold:

            next_point = (
                points[index + 1]
                if index + 1 < len(points)
                else None
            )

            recovery = None

            if next_point is not None:

                recovery = (
                    current["ram_mb"]
                    - next_point["ram_mb"]
                )

            spike_candidates.append(
                {
                    "index": index,
                    "previous": previous,
                    "current": current,
                    "next": next_point,
                    "rise_mb": rise,
                    "recovery_mb": recovery,
                }
            )

    spike = None

    if spike_candidates:

        spike = max(
            spike_candidates,
            key=lambda item: item[
                "rise_mb"
            ],
        )

        result["spike"] = spike

    # --------------------------------------------------------
    # PROCESS SNAPSHOTS
    # --------------------------------------------------------

    process_snapshots = []

    try:

        with open(
            process_input,
            "r",
            encoding="utf-8",
            errors="ignore",
            newline="",
        ) as file:

            reader = csv.DictReader(
                file
            )

            grouped = defaultdict(
                dict
            )

            for row in reader:

                if (
                    row.get("phase")
                    != "movie_playback"
                ):
                    continue

                timestamp = parse_timestamp(
                    row.get(
                        "timestamp",
                        "",
                    )
                )

                rss_kb = safe_float(
                    row.get(
                        "rss_kb"
                    )
                )

                pid = (
                    row.get(
                        "pid",
                        "",
                    )
                    .strip()
                )

                process_name = (
                    row.get(
                        "process_name",
                        "",
                    )
                    .strip()
                )

                if (
                    timestamp is None
                    or rss_kb is None
                    or not process_name
                ):
                    continue

                grouped[
                    timestamp
                ][
                    (
                        pid,
                        process_name,
                    )
                ] = (
                    rss_kb / 1024
                )

            process_snapshots = sorted(
                grouped.items(),
                key=lambda item: item[0],
            )

    except OSError:

        process_snapshots = []

    def nearest_process_snapshot(
        target,
    ):

        if not process_snapshots:
            return None

        timestamp, values = min(
            process_snapshots,
            key=lambda item: abs(
                (
                    item[0]
                    - target
                ).total_seconds()
            ),
        )

        difference = abs(
            (
                timestamp
                - target
            ).total_seconds()
        )

        # Sistem ve proses snapshotları birkaç saniye
        # farkla alınabildiği için 15 saniyeye izin ver.
        if difference > 15:
            return None

        return (
            timestamp,
            values,
        )

    # --------------------------------------------------------
    # MEMORY DETAIL SNAPSHOTS
    # --------------------------------------------------------

    detail_snapshots = []

    for row in detail_rows:

        if (
            row.get("phase")
            != "movie_playback"
        ):
            continue

        timestamp = parse_timestamp(
            row.get(
                "timestamp",
                "",
            )
        )

        if timestamp is None:
            continue

        values = {}

        for field in (
            "anon_pages_kb",
            "cached_kb",
            "shmem_kb",
            "slab_kb",
            "mem_available_kb",
        ):

            value = safe_float(
                row.get(field)
            )

            if value is not None:

                values[field] = (
                    value / 1024
                )

        detail_snapshots.append(
            (
                timestamp,
                values,
            )
        )

    detail_snapshots.sort(
        key=lambda item: item[0]
    )

    def nearest_detail_snapshot(
        target,
    ):

        if not detail_snapshots:
            return None

        timestamp, values = min(
            detail_snapshots,
            key=lambda item: abs(
                (
                    item[0]
                    - target
                ).total_seconds()
            ),
        )

        difference = abs(
            (
                timestamp
                - target
            ).total_seconds()
        )

        # Detay snapshotı sistem ölçümünden
        # birkaç saniye sonra alınabiliyor.
        if difference > 20:
            return None

        return (
            timestamp,
            values,
        )

    # --------------------------------------------------------
    # SPIKE BULGUSU
    # --------------------------------------------------------

    if spike is not None:

        previous = spike[
            "previous"
        ]

        current = spike[
            "current"
        ]

        next_point = spike[
            "next"
        ]

        rise = spike[
            "rise_mb"
        ]

        time_text = (
            current[
                "timestamp"
            ].strftime(
                "%H:%M"
            )
        )

        findings.append(
            (
                f"{time_text} civarında sistem RAM "
                "kullanımında belirgin bir artış "
                "tespit edildi: "
                f"{previous['ram_mb']:.1f} MB → "
                f"{current['ram_mb']:.1f} MB "
                f"({rise:+.1f} MB)."
            )
        )

        previous_process = (
            nearest_process_snapshot(
                previous[
                    "timestamp"
                ]
            )
        )

        current_process = (
            nearest_process_snapshot(
                current[
                    "timestamp"
                ]
            )
        )

        largest_process_change = None

        if (
            previous_process is not None
            and current_process is not None
        ):

            previous_values = (
                previous_process[1]
            )

            current_values = (
                current_process[1]
            )

            changes = []

            for key, current_rss in (
                current_values.items()
            ):

                previous_rss = (
                    previous_values.get(
                        key
                    )
                )

                if previous_rss is None:
                    continue

                difference = (
                    current_rss
                    - previous_rss
                )

                changes.append(
                    (
                        difference,
                        key,
                        previous_rss,
                        current_rss,
                    )
                )

            if changes:

                largest_process_change = max(
                    changes,
                    key=lambda item: item[0],
                )

        if (
            largest_process_change is not None
            and largest_process_change[0] > 0
        ):

            (
                process_change,
                process_key,
                process_before,
                process_after,
            ) = largest_process_change

            pid, process_name = (
                process_key
            )

            findings.append(
                (
                    "Aynı zaman aralığındaki en "
                    "belirgin proses RSS artışı: "
                    f"{process_name} "
                    f"(PID {pid}) "
                    f"{process_before:.1f} MB → "
                    f"{process_after:.1f} MB "
                    f"({process_change:+.1f} MB)."
                )
            )

        # ----------------------------------------------------
        # SPIKE BELLEK BİLEŞENLERİ
        # ----------------------------------------------------

        previous_detail = (
            nearest_detail_snapshot(
                previous[
                    "timestamp"
                ]
            )
        )

        current_detail = (
            nearest_detail_snapshot(
                current[
                    "timestamp"
                ]
            )
        )

        if (
            previous_detail is not None
            and current_detail is not None
        ):

            previous_values = (
                previous_detail[1]
            )

            current_values = (
                current_detail[1]
            )

            detail_labels = {
                "anon_pages_kb":
                    "AnonPages",
                "cached_kb":
                    "Cached",
                "shmem_kb":
                    "Shmem",
                "slab_kb":
                    "Slab",
                "mem_available_kb":
                    "MemAvailable",
            }

            detail_changes = {}

            for field, label in (
                detail_labels.items()
            ):

                before = (
                    previous_values.get(
                        field
                    )
                )

                after_value = (
                    current_values.get(
                        field
                    )
                )

                if (
                    before is None
                    or after_value is None
                ):
                    continue

                detail_changes[
                    label
                ] = (
                    after_value
                    - before
                )

            if detail_changes:

                detail_parts = []

                for label in (
                    "AnonPages",
                    "Cached",
                    "Shmem",
                    "Slab",
                    "MemAvailable",
                ):

                    change = (
                        detail_changes.get(
                            label
                        )
                    )

                    if change is None:
                        continue

                    detail_parts.append(
                        f"{label} "
                        f"{change:+.1f} MB"
                    )

                findings.append(
                    (
                        "Aynı zaman aralığındaki "
                        "bellek detay değişimi: "
                        + ", ".join(
                            detail_parts
                        )
                        + "."
                    )
                )

                positive_components = [
                    (
                        change,
                        label,
                    )
                    for label, change in (
                        detail_changes.items()
                    )
                    if (
                        label
                        != "MemAvailable"
                        and change > 0
                    )
                ]

                if positive_components:

                    (
                        dominant_change,
                        dominant_label,
                    ) = max(
                        positive_components
                    )

                    findings.append(
                        (
                            "Ani sistem RAM artışı, "
                            "ölçülen bellek detayları "
                            "içinde ağırlıklı olarak "
                            f"{dominant_label} "
                            f"artışıyla "
                            f"({dominant_change:+.1f} MB) "
                            "örtüşmektedir."
                        )
                    )

                result[
                    "memory_detail_change"
                ] = detail_changes

        recovery = spike.get(
            "recovery_mb"
        )

        if (
            next_point is not None
            and recovery is not None
            and recovery >= rise * 0.50
        ):

            findings.append(
                (
                    "RAM artışı sonraki snapshotta "
                    f"{next_point['ram_mb']:.1f} MB "
                    "seviyesine geri döndüğü için "
                    "geçici nitelikte görünmektedir."
                )
            )

        elif next_point is not None:

            findings.append(
                (
                    "RAM artışı sonraki snapshotta "
                    "tam olarak geri dönmemiştir; "
                    "devam eden ölçümlerle birlikte "
                    "değerlendirilmelidir."
                )
            )

    else:

        findings.append(
            (
                "Film snapshotları arasında "
                "belirgin ani RAM sıçraması "
                "tespit edilmedi."
            )
        )

    # --------------------------------------------------------
    # SÜREKLİ ARTIŞ EĞİLİMİ
    # --------------------------------------------------------

    first_ram = points[0][
        "ram_mb"
    ]

    last_ram = points[-1][
        "ram_mb"
    ]

    total_change = (
        last_ram
        - first_ram
    )

    total_percent = (
        (
            total_change
            / first_ram
        )
        * 100
        if first_ram
        else 0
    )

    positive_transitions = sum(
        1
        for previous, current in zip(
            points,
            points[1:],
        )
        if (
            current["ram_mb"]
            > previous["ram_mb"]
        )
    )

    transition_count = max(
        len(points) - 1,
        1,
    )

    positive_ratio = (
        positive_transitions
        / transition_count
    )

    sustained_growth = (
        total_change
        > max(
            50.0,
            first_ram * 0.05,
        )
        and positive_ratio >= 0.70
    )

    result[
        "sustained_growth"
    ] = sustained_growth

    result[
        "first_ram_mb"
    ] = first_ram

    result[
        "last_ram_mb"
    ] = last_ram

    result[
        "total_change_mb"
    ] = total_change

    result[
        "total_change_percent"
    ] = total_percent

    if sustained_growth:

        findings.append(
            (
                "Film boyunca belirgin bir yükselen "
                "RAM eğilimi gözlenmiştir. "
                "Bu durum tek başına memory leak "
                "kanıtı değildir ve ek testlerle "
                "doğrulanmalıdır."
            )
        )

    else:

        findings.append(
            (
                "Film süresince sürekli yükselen "
                "belirgin bir RAM eğilimi "
                "gözlenmemiştir "
                f"(ilk snapshot {first_ram:.1f} MB, "
                f"son snapshot {last_ram:.1f} MB, "
                f"fark {total_change:+.1f} MB / "
                f"{total_percent:+.1f}%)."
            )
        )

    return result


# ============================================================
# HTML
# ============================================================

def create_html_report(
    output_file,
    run_name,
    metadata,
    summary,
    process_results,
    quality,
    timeline_analysis,
):

    baseline = summary[
        "movie_baseline"
    ]

    movie = summary[
        "movie_playback"
    ]

    after = summary[
        "after_movie"
    ]

    baseline_ram = baseline[
        "avg_ram_mb"
    ]

    movie_ram = movie[
        "avg_ram_mb"
    ]

    after_ram = after[
        "avg_ram_mb"
    ]

    movie_change = None
    recovery_gap = None

    if (
        baseline_ram is not None
        and movie_ram is not None
    ):

        movie_change = (
            movie_ram
            - baseline_ram
        )

    if (
        baseline_ram is not None
        and after_ram is not None
    ):

        recovery_gap = (
            after_ram
            - baseline_ram
        )

    process_rows = []

    for item in process_results[:12]:

        process_rows.append(
            f"""
            <tr>
                <td>{html.escape(item["process_name"])}</td>
                <td>{format_number(item["baseline_avg_mb"])}</td>
                <td>{format_number(item["movie_avg_mb"])}</td>
                <td>{format_number(item["movie_change_mb"])}</td>
                <td>{format_number(item["after_avg_mb"])}</td>
                <td>{html.escape(item["status"])}</td>
            </tr>
            """
        )

    quality_class = (
        "good"
        if quality["score"] >= 90
        else (
            "warning"
            if quality["score"] >= 60
            else "bad"
        )
    )

    recovery_text = (
        f"{recovery_gap:+.1f} MB"
        if recovery_gap is not None
        else "—"
    )

    movie_change_text = (
        f"{movie_change:+.1f} MB"
        if movie_change is not None
        else "—"
    )

    duration = metadata.get(
        "movie_duration_minutes",
        "—",
    )

    snapshot_interval = metadata.get(
        "snapshot_interval_minutes",
        "—",
    )

    timeline_findings_html = (
        "\n".join(
            (
                "<li>"
                + html.escape(
                    finding
                )
                + "</li>"
            )
            for finding in (
                timeline_analysis.get(
                    "findings",
                    [],
                )
            )
        )
    )

    content = f"""<!DOCTYPE html>
<html lang="tr">

<head>

<meta charset="UTF-8">

<title>
Smart TV Long-duration Movie Test Report
</title>

<style>

body {{
    margin: 0;
    background: #0b1120;
    color: #f8fafc;
    font-family: Arial, sans-serif;
}}

.container {{
    max-width: 1100px;
    margin: 0 auto;
    padding: 40px 28px;
}}

h1 {{
    margin-bottom: 6px;
}}

.subtitle {{
    color: #94a3b8;
    margin-bottom: 28px;
}}

.grid {{
    display: grid;
    grid-template-columns:
        repeat(4, 1fr);
    gap: 12px;
    margin-bottom: 18px;
}}

.card {{
    background: #172033;
    border: 1px solid #263244;
    border-radius: 12px;
    padding: 20px;
    margin-bottom: 18px;
}}

.kpi span {{
    display: block;
    color: #94a3b8;
    font-size: 12px;
    margin-bottom: 7px;
}}

.kpi strong {{
    font-size: 22px;
}}

table {{
    width: 100%;
    border-collapse: collapse;
}}

th,
td {{
    padding: 11px;
    border-bottom:
        1px solid #263244;
    text-align: left;
}}

th {{
    color: #94a3b8;
    font-size: 12px;
}}

.good {{
    color: #86efac;
}}

.warning {{
    color: #fde68a;
}}

.bad {{
    color: #fca5a5;
}}

img {{
    max-width: 100%;
    border-radius: 8px;
}}

.note {{
    color: #94a3b8;
    line-height: 1.6;
    font-size: 13px;
}}

@media (max-width: 800px) {{

    .grid {{
        grid-template-columns:
            repeat(2, 1fr);
    }}

}}

</style>

</head>

<body>

<div class="container">

<h1>
Uzun Süreli Film Performans Raporu
</h1>

<div class="subtitle">
Test: {html.escape(run_name)}
&nbsp; • &nbsp;
Film süresi: {duration} dk
&nbsp; • &nbsp;
Snapshot aralığı: {snapshot_interval} dk
</div>


<div class="grid">

<div class="card kpi">
<span>Film Öncesi RAM</span>
<strong>
{format_number(baseline_ram)} MB
</strong>
</div>

<div class="card kpi">
<span>Film Ortalama RAM</span>
<strong>
{format_number(movie_ram)} MB
</strong>
</div>

<div class="card kpi">
<span>Film Maksimum RAM</span>
<strong>
{format_number(movie["max_ram_mb"])} MB
</strong>
</div>

<div class="card kpi">
<span>Film Sonrası RAM</span>
<strong>
{format_number(after_ram)} MB
</strong>
</div>

</div>


<div class="grid">

<div class="card kpi">
<span>Film RAM Değişimi</span>
<strong>
{movie_change_text}
</strong>
</div>

<div class="card kpi">
<span>Toparlanma Farkı</span>
<strong>
{recovery_text}
</strong>
</div>

<div class="card kpi">
<span>Film Load Average</span>
<strong>
{format_number(movie["avg_load_1m"], 2)}
</strong>
</div>

<div class="card kpi">
<span>Veri Kalitesi</span>
<strong class="{quality_class}">
{quality["score"]:.1f}/100
({quality["grade"]})
</strong>
</div>

</div>


<div class="card">

<h2>
RAM Zaman Çizgisi
</h2>

<img
src="movie_ram_timeline.png"
alt="Film RAM zaman çizgisi"
>

</div>


<div class="card">

<h2>
Zaman Çizelgesi Bulguları
</h2>

<ul class="note">
{timeline_findings_html}
</ul>

</div>


<div class="card">

<h2>
Proses Değişimleri
</h2>

<table>

<thead>

<tr>
<th>Proses</th>
<th>Önce MB</th>
<th>Film MB</th>
<th>Değişim MB</th>
<th>Sonra MB</th>
<th>Durum</th>
</tr>

</thead>

<tbody>

{''.join(process_rows)}

</tbody>

</table>

</div>


<div class="card">

<h2>
En Büyük Proses Artışları
</h2>

<img
src="movie_process_top_changes.png"
alt="Film proses RSS değişimleri"
>

</div>


<div class="card note">

<strong>Değerlendirme notu:</strong>

Film sırasında RAM veya proses RSS değerinin
artması tek başına memory leak veya performans
hatası anlamına gelmez.

Film sonrasında kaynakların başlangıç seviyesine
yaklaşması, testin süresi, kullanılan içerik,
cache davranışı ve sistem koşullarıyla birlikte
değerlendirilmelidir.

</div>

</div>

</body>

</html>
"""

    output_file.write_text(
        content,
        encoding="utf-8",
    )


# ============================================================
# MAIN
# ============================================================

def main():

    args = parse_arguments()

    output_dir = (
        args.output_dir
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    if not args.system_input.exists():

        raise RuntimeError(
            "system_scenarios.csv bulunamadı."
        )

    if not args.metadata_input.exists():

        raise RuntimeError(
            "run_metadata.json bulunamadı."
        )

    metadata = json.loads(
        args.metadata_input.read_text(
            encoding="utf-8"
        )
    )

    if metadata.get(
        "test_type"
    ) != "movie":

        raise RuntimeError(
            "Bu analiz yalnızca movie "
            "test tipi için kullanılabilir."
        )

    system_rows = read_csv(
        args.system_input
    )

    process_rows = read_csv(
        args.process_input
    )

    detail_rows = read_csv(
        args.detail_input
    )

    system_summary = (
        analyze_system(
            system_rows
        )
    )

    process_results = (
        analyze_processes(
            process_rows
        )
    )

    memory_summary = (
        analyze_memory_detail(
            detail_rows
        )
    )

    quality = analyze_quality(
        system_rows,
        metadata,
        detail_rows,
    )

    # --------------------------------------------------------
    # PERFORMANCE SUMMARY
    # GUI uyumluluğu için standart isim korunuyor.
    # --------------------------------------------------------

    performance_rows = []

    for phase in SYSTEM_PHASES:

        item = system_summary[
            phase
        ]

        performance_rows.append(
            {
                "phase": phase,
                "average_ram_mb": (
                    item[
                        "avg_ram_mb"
                    ]
                ),
                "maximum_ram_mb": (
                    item[
                        "max_ram_mb"
                    ]
                ),
                "minimum_ram_mb": (
                    item[
                        "min_ram_mb"
                    ]
                ),
                "average_load_1m": (
                    item[
                        "avg_load_1m"
                    ]
                ),
                "measurement_count": (
                    item[
                        "count"
                    ]
                ),
            }
        )

    write_csv(
        output_dir
        / "performance_summary.csv",
        [
            "phase",
            "average_ram_mb",
            "maximum_ram_mb",
            "minimum_ram_mb",
            "average_load_1m",
            "measurement_count",
        ],
        performance_rows,
    )

    # --------------------------------------------------------
    # MOVIE SUMMARY
    # --------------------------------------------------------

    baseline = system_summary[
        "movie_baseline"
    ]

    movie = system_summary[
        "movie_playback"
    ]

    after = system_summary[
        "after_movie"
    ]

    baseline_ram = baseline[
        "avg_ram_mb"
    ]

    movie_ram = movie[
        "avg_ram_mb"
    ]

    after_ram = after[
        "avg_ram_mb"
    ]

    movie_change = (
        movie_ram - baseline_ram
        if (
            movie_ram is not None
            and baseline_ram is not None
        )
        else None
    )

    recovery_gap = (
        after_ram - baseline_ram
        if (
            after_ram is not None
            and baseline_ram is not None
        )
        else None
    )

    movie_summary_row = {
        "run_name": (
            args.run_name
        ),
        "total_samples": (
            len(system_rows)
        ),
        "baseline_samples": (
            baseline["count"]
        ),
        "movie_snapshots": (
            movie["count"]
        ),
        "after_samples": (
            after["count"]
        ),
        "baseline_avg_ram_mb": (
            baseline_ram
        ),
        "movie_avg_ram_mb": (
            movie_ram
        ),
        "movie_max_ram_mb": (
            movie[
                "max_ram_mb"
            ]
        ),
        "after_avg_ram_mb": (
            after_ram
        ),
        "movie_change_mb": (
            movie_change
        ),
        "movie_change_percent": (
            percent_change(
                baseline_ram,
                movie_ram,
            )
        ),
        "recovery_gap_mb": (
            recovery_gap
        ),
        "baseline_avg_load_1m": (
            baseline[
                "avg_load_1m"
            ]
        ),
        "movie_avg_load_1m": (
            movie[
                "avg_load_1m"
            ]
        ),
        "movie_max_load_1m": (
            movie[
                "max_load_1m"
            ]
        ),
        "after_avg_load_1m": (
            after[
                "avg_load_1m"
            ]
        ),
        "quality_score": (
            quality["score"]
        ),
        "quality_grade": (
            quality["grade"]
        ),
    }

    write_csv(
        output_dir
        / "movie_summary.csv",
        list(
            movie_summary_row.keys()
        ),
        [
            movie_summary_row
        ],
    )

    # --------------------------------------------------------
    # PROCESS CSV
    # --------------------------------------------------------

    process_output_rows = []

    for item in process_results:

        process_output_rows.append(
            {
                key: (
                    round(value, 3)
                    if isinstance(
                        value,
                        float,
                    )
                    else value
                )
                for key, value in (
                    item.items()
                )
            }
        )

    write_csv(
        output_dir
        / "movie_process_changes.csv",
        [
            "process_name",
            "baseline_avg_mb",
            "movie_avg_mb",
            "movie_max_mb",
            "after_avg_mb",
            "movie_change_mb",
            "after_gap_mb",
            "status",
        ],
        process_output_rows,
    )

    # --------------------------------------------------------
    # MEMORY DETAIL CSV
    # --------------------------------------------------------

    memory_fields = [
        "phase",
    ]

    if memory_summary:

        memory_fields.extend(
            key
            for key in (
                memory_summary[0]
                .keys()
            )
            if key != "phase"
        )

    write_csv(
        output_dir
        / "movie_memory_detail_summary.csv",
        memory_fields,
        memory_summary,
    )

    # --------------------------------------------------------
    # QUALITY FILES
    # --------------------------------------------------------

    quality_components = (
        quality[
            "components"
        ]
    )

    write_csv(
        output_dir
        / "movie_quality_components.csv",
        [
            "component",
            "score",
            "maximum",
        ],
        quality_components,
    )

    # GUI uyumluluğu
    write_csv(
        output_dir
        / "quality_components.csv",
        [
            "component",
            "score",
            "maximum",
        ],
        quality_components,
    )

    quality_lines = [
        "=== MOVIE TEST QUALITY ANALYSIS ===",
        "",
        (
            "- Toplam test kalitesi: "
            f"{quality['score']:.2f}/100"
        ),
        (
            "- Kalite sınıfı: "
            f"{quality['grade']} — "
            f"{quality['grade_text']}"
        ),
        "",
        "Film testi aşamaları:",
    ]

    for phase, expected_count in (
        quality[
            "expected"
        ].items()
    ):

        actual = quality[
            "phase_counts"
        ].get(
            phase,
            0,
        )

        quality_lines.append(
            f"- {phase}: "
            f"{actual}/{expected_count}"
        )

    quality_lines.append(
        ""
    )

    quality_lines.append(
        "Bellek detay snapshotları:"
    )

    for phase, expected_count in (
        quality[
            "detail_expected"
        ].items()
    ):

        actual = quality[
            "detail_phase_counts"
        ].get(
            phase,
            0,
        )

        quality_lines.append(
            f"- {phase}: "
            f"{actual}/{expected_count}"
        )

    quality_lines.extend(
        [
            "",
            (
                "- Bozuk sayısal ölçüm satırı: "
                f"{quality['invalid_numeric']}"
            ),
            (
                "- Geçersiz zaman damgası: "
                f"{quality['invalid_timestamp']}"
            ),
            (
                "- Örnekleme düzenine uygun geçişler: "
                f"%{quality['interval_ratio'] * 100:.1f}"
            ),
            (
                "- Yinelenen phase/timestamp: "
                f"{quality['duplicate_count']}"
            ),
            "",
            (
                "Bu puan TV performans notu değil, "
                "film testi verisinin güvenilirlik "
                "değerlendirmesidir."
            ),
        ]
    )

    quality_text = (
        "\n".join(
            quality_lines
        )
        + "\n"
    )

    (
        output_dir
        / "movie_quality_report.txt"
    ).write_text(
        quality_text,
        encoding="utf-8",
    )

    # GUI uyumluluğu
    (
        output_dir
        / "quality_report.txt"
    ).write_text(
        quality_text,
        encoding="utf-8",
    )

    # --------------------------------------------------------
    # FINDINGS
    # --------------------------------------------------------

    timeline_analysis = (
        analyze_movie_timeline(
            system_rows,
            args.process_input,
            detail_rows,
        )
    )

    findings = []

    if movie_change is not None:

        findings.append(
            (
                "Film sırasında ortalama sistem RAM "
                f"değişimi: {movie_change:+.1f} MB."
            )
        )

    if recovery_gap is not None:

        findings.append(
            (
                "Film sonrasında başlangıca göre RAM "
                f"farkı: {recovery_gap:+.1f} MB."
            )
        )

    positive_processes = [
        item
        for item in process_results
        if (
            item[
                "movie_change_mb"
            ]
            is not None
            and item[
                "movie_change_mb"
            ] > 0
        )
    ]

    if positive_processes:

        largest = (
            positive_processes[0]
        )

        findings.append(
            (
                "En yüksek ortalama proses RSS "
                "artışı: "
                f"{largest['process_name']} "
                f"{largest['movie_change_mb']:+.1f} MB."
            )
        )

    else:

        findings.append(
            (
                "Film sırasında anlamlı pozitif "
                "proses RSS değişimi tespit edilmedi."
            )
        )

    findings.extend(
        timeline_analysis[
            "findings"
        ]
    )

    findings.append(
        (
            "Bu değişimler tek başına memory leak "
            "veya performans hatası kanıtı değildir."
        )
    )

    (
        output_dir
        / "movie_findings.txt"
    ).write_text(
        "\n".join(
            f"- {item}"
            for item in findings
        ),
        encoding="utf-8",
    )

    # --------------------------------------------------------
    # GRAPHS
    # --------------------------------------------------------

    create_ram_graph(
        system_rows,
        output_dir
        / "movie_ram_timeline.png",
    )

    process_graph_created = (
        create_process_graph(
            process_results,
            output_dir
            / "movie_process_top_changes.png",
        )
    )

    if not process_graph_created:

        # HTML'de kırık görsel olmaması için
        # boş ama geçerli bir grafik oluştur.
        figure = plt.figure(
            figsize=(10, 4)
        )

        axis = figure.add_subplot(
            111
        )

        axis.text(
            0.5,
            0.5,
            (
                "Film sırasında pozitif proses "
                "RSS artışı tespit edilmedi."
            ),
            ha="center",
            va="center",
            transform=axis.transAxes,
        )

        axis.axis(
            "off"
        )

        figure.tight_layout()

        figure.savefig(
            output_dir
            / "movie_process_top_changes.png",
            dpi=140,
        )

        plt.close(
            figure
        )

    create_quality_graph(
        quality_components,
        output_dir
        / "movie_quality_components.png",
    )

    # GUI uyumluluğu için
    shutil.copyfile(
        output_dir
        / "movie_quality_components.png",
        output_dir
        / "quality_components.png",
    )

    # --------------------------------------------------------
    # HTML
    # --------------------------------------------------------

    movie_html = (
        output_dir
        / "movie_report.html"
    )

    create_html_report(
        movie_html,
        args.run_name,
        metadata,
        system_summary,
        process_results,
        quality,
        timeline_analysis,
    )

    # GUI test tamamlanma kontrolü şu an standart rapor
    # adına baktığı için aynı filmi bu adla da sakla.
    shutil.copyfile(
        movie_html,
        output_dir
        / "smart_tv_performance_report.html",
    )

    # --------------------------------------------------------
    # CONSOLE SUMMARY
    # --------------------------------------------------------

    print(
        "\n"
        + "=" * 66
    )

    print(
        "UZUN SÜRELİ FİLM ANALİZİ TAMAMLANDI"
    )

    print(
        "=" * 66
    )

    print(
        "Film öncesi RAM : "
        f"{format_number(baseline_ram)} MB"
    )

    print(
        "Film ort. RAM   : "
        f"{format_number(movie_ram)} MB"
    )

    print(
        "Film maks. RAM  : "
        f"{format_number(movie['max_ram_mb'])} MB"
    )

    print(
        "Film sonrası RAM: "
        f"{format_number(after_ram)} MB"
    )

    print(
        "Toparlanma farkı: "
        f"{format_number(recovery_gap)} MB"
    )

    print(
        "Veri kalitesi   : "
        f"{quality['score']:.1f}/100 "
        f"({quality['grade']})"
    )

    print(
        "\nRapor:"
    )

    print(
        output_dir
        / "movie_report.html"
    )


if __name__ == "__main__":

    try:
        main()

    except RuntimeError as error:

        print(
            f"\nHATA: {error}"
        )

        raise SystemExit(
            1
        ) from error

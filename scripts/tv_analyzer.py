from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
SCRIPT_DIR = PROJECT_DIR / "scripts"

DEFAULT_SYSTEM_INPUT = (
    PROJECT_DIR / "data" / "processed" / "all_scenarios.csv"
)

DEFAULT_PROCESS_INPUT = (
    PROJECT_DIR / "data" / "processed" / "process_snapshots.csv"
)

DEFAULT_DETAIL_INPUT = (
    PROJECT_DIR / "data" / "processed" / "memory_detail.csv"
)

DEFAULT_OUTPUT_DIR = PROJECT_DIR / "reports"


def run_script(
    script_name: str,
    arguments: list[str],
    propagate_interrupt: bool = False,
) -> bool:
    script_path = SCRIPT_DIR / script_name

    if not script_path.exists():
        print(f"\nEksik script: {script_path}")
        return False

    command = [
        sys.executable,
        str(script_path),
        *arguments,
    ]

    print("\n" + "=" * 66)
    print(f"Çalıştırılıyor: {script_name}")
    print("=" * 66)

    result = subprocess.run(
        command,
        cwd=PROJECT_DIR,
        check=False,
    )

    if result.returncode != 0:
        print(
            f"\nHATA: {script_name} başarısız oldu. "
            f"Çıkış kodu: {result.returncode}"
        )

        if (
            propagate_interrupt
            and result.returncode == 130
        ):
            raise SystemExit(130)

        return False

    print(f"\nTamamlandı: {script_name}")
    return True


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Smart TV sistem kaynak ve performans "
            "analizlerini tek komuttan yönetir."
        )
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    # SYSTEM
    system_parser = subparsers.add_parser(
        "system",
        help="Senaryo bazlı sistem RAM analizini çalıştırır.",
    )

    system_parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_SYSTEM_INPUT,
    )

    system_parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
    )

    system_parser.add_argument(
        "--prefix",
        default="performance",
    )

    system_parser.add_argument(
        "--title",
        default="Smart TV RAM Usage by Scenario",
    )

    # PROCESS
    process_parser = subparsers.add_parser(
        "process",
        help="Proses bazlı RAM analizini çalıştırır.",
    )

    process_parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_PROCESS_INPUT,
    )

    process_parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
    )

    process_parser.add_argument(
        "--prefix",
        default="process",
    )

    process_parser.add_argument(
        "--top",
        type=int,
        default=10,
    )

    # DETAIL
    detail_parser = subparsers.add_parser(
        "detail",
        help="Ayrıntılı /proc/meminfo analizini çalıştırır.",
    )

    detail_parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_DETAIL_INPUT,
    )

    detail_parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
    )

    detail_parser.add_argument(
        "--prefix",
        default="memory_detail",
    )

    detail_parser.add_argument(
        "--tolerance",
        type=float,
        default=20.0,
    )

    # QUALITY
    quality_parser = subparsers.add_parser(
        "quality",
        help="Test veri setinin kalite puanını hesaplar.",
    )

    quality_parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_SYSTEM_INPUT,
    )

    quality_parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
    )

    quality_parser.add_argument(
        "--prefix",
        default="quality",
    )

    # COMPARE
    compare_parser = subparsers.add_parser(
        "compare",
        help="İki performans testini karşılaştırır.",
    )

    compare_parser.add_argument(
        "--baseline",
        type=Path,
        required=True,
        help="Referans test CSV dosyası.",
    )

    compare_parser.add_argument(
        "--current",
        type=Path,
        required=True,
        help="Karşılaştırılacak test CSV dosyası.",
    )

    compare_parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR / "comparison",
        help="Karşılaştırma raporlarının kaydedileceği klasör.",
    )

    compare_parser.add_argument(
        "--prefix",
        default="comparison",
        help="Oluşturulan rapor dosyalarının öneki.",
    )

    compare_parser.add_argument(
        "--baseline-name",
        default="Baseline",
        help="Referans testin raporda görünen adı.",
    )

    compare_parser.add_argument(
        "--current-name",
        default="Current",
        help="İkinci testin raporda görünen adı.",
    )

    # RUN TEST
    run_test_parser = subparsers.add_parser(
        "run-test",
        help="Smart TV otomatik performans testini çalıştırır.",
    )

    run_test_parser.add_argument(
        "--port",
        default="/dev/serial/by-id/usb-FTDI_Dual_RS232-if01-port0",
        help="TV seri portu.",
    )

    run_test_parser.add_argument(
        "--baud",
        type=int,
        default=115200,
        help="Seri bağlantı baud hızı.",
    )

    run_test_parser.add_argument(
        "--interval",
        type=int,
        default=5,
        help="Ölçümler arasındaki saniye.",
    )

    run_test_parser.add_argument(
        "--run-name",
        help="Test koşusunun adı.",
    )

    run_test_parser.add_argument(
        "--quick-check",
        action="store_true",
        help="3 ölçümlük kısa bağlantı testi yapar.",
    )

    run_test_parser.add_argument(
        "--movie-test",
        action="store_true",
        help="Uzun süreli film performans testi yapar.",
    )


    run_test_parser.add_argument(
        "--movie-snapshot-interval-minutes",
        type=int,
        default=5,
        help="Film snapshot aralığı (dakika).",
    )

    run_test_parser.add_argument(
        "--skip-analysis",
        action="store_true",
        help="Test sonunda otomatik analizleri çalıştırmaz.",
    )

    # REPORT
    report_parser = subparsers.add_parser(
        "report",
        help="Mevcut analizlerden HTML raporu oluşturur.",
    )

    report_parser.add_argument(
        "--report-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
    )

    report_parser.add_argument(
        "--output-name",
        default="smart_tv_performance_report.html",
    )

    # ALL
    all_parser = subparsers.add_parser(
        "all",
        help="Bütün analizleri ve HTML raporunu çalıştırır.",
    )

    all_parser.add_argument(
        "--system-input",
        type=Path,
        default=DEFAULT_SYSTEM_INPUT,
    )

    all_parser.add_argument(
        "--process-input",
        type=Path,
        default=DEFAULT_PROCESS_INPUT,
    )

    all_parser.add_argument(
        "--detail-input",
        type=Path,
        default=DEFAULT_DETAIL_INPUT,
    )

    all_parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
    )

    all_parser.add_argument(
        "--title",
        default="Smart TV RAM Usage by Scenario",
    )

    all_parser.add_argument(
        "--top",
        type=int,
        default=10,
    )

    all_parser.add_argument(
        "--tolerance",
        type=float,
        default=20.0,
    )

    all_parser.add_argument(
        "--no-report",
        action="store_true",
        help="HTML raporu oluşturmadan analizleri çalıştırır.",
    )

    return parser


def run_system(arguments: argparse.Namespace) -> bool:
    return run_script(
        "analyze.py",
        [
            "--input",
            str(arguments.input),
            "--output-dir",
            str(arguments.output_dir),
            "--prefix",
            arguments.prefix,
            "--title",
            arguments.title,
        ],
    )


def run_process(arguments: argparse.Namespace) -> bool:
    return run_script(
        "process_analyze.py",
        [
            "--input",
            str(arguments.input),
            "--output-dir",
            str(arguments.output_dir),
            "--prefix",
            arguments.prefix,
            "--top",
            str(arguments.top),
        ],
    )


def run_detail(arguments: argparse.Namespace) -> bool:
    return run_script(
        "memory_detail_analyze.py",
        [
            "--input",
            str(arguments.input),
            "--output-dir",
            str(arguments.output_dir),
            "--prefix",
            arguments.prefix,
            "--tolerance",
            str(arguments.tolerance),
        ],
    )


def run_quality(arguments: argparse.Namespace) -> bool:
    return run_script(
        "quality_check.py",
        [
            "--input",
            str(arguments.input),
            "--output-dir",
            str(arguments.output_dir),
            "--prefix",
            arguments.prefix,
        ],
    )

def run_compare(arguments: argparse.Namespace) -> bool:
    return run_script(
        "compare_tests.py",
        [
            "--baseline",
            str(arguments.baseline),
            "--current",
            str(arguments.current),
            "--output-dir",
            str(arguments.output_dir),
            "--prefix",
            arguments.prefix,
            "--baseline-name",
            arguments.baseline_name,
            "--current-name",
            arguments.current_name,
        ],
    )

def run_test(
    arguments: argparse.Namespace,
) -> bool:

    command_arguments = [
        "--port",
        arguments.port,
        "--baud",
        str(arguments.baud),
        "--interval",
        str(arguments.interval),
    ]

    if arguments.run_name:
        command_arguments.extend(
            [
                "--run-name",
                arguments.run_name,
            ]
        )

    if arguments.quick_check:
        command_arguments.append(
            "--quick-check"
        )

    if arguments.movie_test:

        command_arguments.extend(
            [
                "--movie-test",
                "--movie-snapshot-interval-minutes",
                str(
                    arguments.movie_snapshot_interval_minutes
                ),
            ]
        )

    if arguments.skip_analysis:
        command_arguments.append(
            "--skip-analysis"
        )

    return run_script(
        "test_runner.py",
        command_arguments,
        propagate_interrupt=True,
    )

def run_report(arguments: argparse.Namespace) -> bool:
    return run_script(
        "generate_report.py",
        [
            "--report-dir",
            str(arguments.report_dir),
            "--output-name",
            arguments.output_name,
        ],
    )


def run_all(arguments: argparse.Namespace) -> bool:
    output_dir = arguments.output_dir

    analyses = [
        (
            "analyze.py",
            [
                "--input",
                str(arguments.system_input),
                "--output-dir",
                str(output_dir),
                "--prefix",
                "performance",
                "--title",
                arguments.title,
            ],
        ),
        (
            "process_analyze.py",
            [
                "--input",
                str(arguments.process_input),
                "--output-dir",
                str(output_dir),
                "--prefix",
                "process",
                "--top",
                str(arguments.top),
            ],
        ),
        (
            "memory_detail_analyze.py",
            [
                "--input",
                str(arguments.detail_input),
                "--output-dir",
                str(output_dir),
                "--prefix",
                "memory_detail",
                "--tolerance",
                str(arguments.tolerance),
            ],
        ),
        (
            "quality_check.py",
            [
                "--input",
                str(arguments.system_input),
                "--output-dir",
                str(output_dir),
                "--prefix",
                "quality",
            ],
        ),
    ]

    for script_name, script_arguments in analyses:
        if not run_script(script_name, script_arguments):
            return False

    if arguments.no_report:
        return True

    return run_script(
        "generate_report.py",
        [
            "--report-dir",
            str(output_dir),
            "--output-name",
            "smart_tv_performance_report.html",
        ],
    )


def main() -> None:
    parser = create_parser()
    arguments = parser.parse_args()

    if arguments.command == "system":
        success = run_system(arguments)

    elif arguments.command == "process":
        success = run_process(arguments)

    elif arguments.command == "detail":
        success = run_detail(arguments)

    elif arguments.command == "quality":
        success = run_quality(arguments)

    elif arguments.command == "compare":
        success = run_compare(arguments)

    elif arguments.command == "run-test":
        success = run_test(arguments)

    elif arguments.command == "report":
        success = run_report(arguments)

    elif arguments.command == "all":
        success = run_all(arguments)

    else:
        success = False

    if not success:
        raise SystemExit(1)

    print("\n" + "=" * 66)
    print("İŞLEM BAŞARIYLA TAMAMLANDI")
    print("=" * 66)


if __name__ == "__main__":
    main()

from datetime import datetime
from pathlib import Path
import argparse
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parent.parent
REPORT_DIR = PROJECT_DIR / "reports"
OUTPUT_FILE = REPORT_DIR / "smart_tv_performance_report.html"

def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Smart TV performans HTML raporu oluşturur."
    )

    parser.add_argument(
        "--report-dir",
        type=Path,
        default=REPORT_DIR,
        help="Analiz dosyalarının bulunduğu rapor klasörü.",
    )

    parser.add_argument(
        "--output-name",
        default="smart_tv_performance_report.html",
        help="Oluşturulacak HTML dosyasının adı.",
    )

    return parser.parse_args()

def read_indexed_csv(filename: str) -> pd.DataFrame:
    file_path = REPORT_DIR / filename

    if not file_path.exists():
        return pd.DataFrame()

    return pd.read_csv(file_path, index_col=0)


def read_standard_csv(filename: str) -> pd.DataFrame:
    file_path = REPORT_DIR / filename

    if not file_path.exists():
        return pd.DataFrame()

    return pd.read_csv(file_path)


def dataframe_to_html(
    dataframe: pd.DataFrame,
    index: bool = True,
) -> str:
    if dataframe.empty:
        return "<p class='missing'>No data available.</p>"

    formatted = dataframe.copy()

    numeric_columns = formatted.select_dtypes(
        include="number"
    ).columns

    formatted[numeric_columns] = formatted[
        numeric_columns
    ].round(2)

    return formatted.to_html(
        index=index,
        classes="data-table",
        border=0,
    )


def get_value(
    dataframe: pd.DataFrame,
    row: str,
    column: str,
    default: float = 0.0,
) -> float:
    try:
        return float(dataframe.loc[row, column])
    except (KeyError, TypeError, ValueError):
        return default


def get_difference(
    dataframe: pd.DataFrame,
    metric_name: str,
    default: float = 0.0,
) -> float:
    try:
        row = dataframe[
            dataframe["metric"] == metric_name
        ]

        if row.empty:
            return default

        return float(row.iloc[0]["value"])
    except (KeyError, TypeError, ValueError):
        return default


def main() -> None:
    global REPORT_DIR, OUTPUT_FILE

    arguments = parse_arguments()

    REPORT_DIR = arguments.report_dir

    if not REPORT_DIR.is_absolute():
        REPORT_DIR = PROJECT_DIR / REPORT_DIR

    OUTPUT_FILE = (
        REPORT_DIR / arguments.output_name
    )

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )
    performance_summary = read_indexed_csv(
        "performance_summary.csv"
    )

    process_analysis = read_indexed_csv(
        "process_memory_analysis.csv"
    )

    memory_summary = read_indexed_csv(
        "memory_detail_summary_mb.csv"
    )

    memory_differences = read_standard_csv(
        "memory_detail_differences.csv"
    )

    home_ram = get_value(
        performance_summary,
        "home_screen",
        "average_ram_mb",
    )

    video_ram = get_value(
        performance_summary,
        "video_playback",
        "average_ram_mb",
    )

    after_ram = get_value(
        performance_summary,
        "after_video",
        "average_ram_mb",
    )

    video_ram_change = video_ram - home_ram
    remaining_ram_change = after_ram - home_ram

    available_drop = get_difference(
        memory_differences,
        "available_memory_drop_mb",
    )

    memory_recovered = get_difference(
        memory_differences,
        "memory_recovered_mb",
    )

    recovery_ratio = get_difference(
        memory_differences,
        "recovery_ratio_percent",
    )

    anon_change = get_difference(
        memory_differences,
        "anon_pages_video_change_mb",
    )

    if recovery_ratio >= 95:
        recovery_status = "Memory returned to the initial level."
        recovery_class = "success"
    else:
        recovery_status = (
            "Memory did not fully return to the initial level."
        )
        recovery_class = "warning"

    generated_at = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta
        name="viewport"
        content="width=device-width, initial-scale=1.0"
    >
    <title>Smart TV Performance Analysis Report</title>

    <style>
        body {{
            margin: 0;
            background: #f4f6f8;
            color: #1f2933;
            font-family: Arial, Helvetica, sans-serif;
            line-height: 1.5;
        }}

        .container {{
            width: min(1150px, 92%);
            margin: 35px auto;
        }}

        header {{
            padding: 35px;
            color: white;
            background: #18212b;
            border-radius: 14px;
        }}

        header h1 {{
            margin: 0 0 8px;
            font-size: 32px;
        }}

        header p {{
            margin: 4px 0;
            color: #d5dde5;
        }}

        section {{
            margin-top: 24px;
            padding: 28px;
            background: white;
            border-radius: 14px;
            box-shadow: 0 3px 14px rgba(0, 0, 0, 0.07);
        }}

        h2 {{
            margin-top: 0;
            padding-bottom: 10px;
            border-bottom: 2px solid #e6eaee;
        }}

        h3 {{
            margin-top: 26px;
        }}

        .cards {{
            display: grid;
            grid-template-columns:
                repeat(auto-fit, minmax(210px, 1fr));
            gap: 16px;
        }}

        .card {{
            padding: 18px;
            background: #f7f9fb;
            border: 1px solid #e3e8ed;
            border-radius: 10px;
        }}

        .card .label {{
            color: #52606d;
            font-size: 14px;
        }}

        .card .value {{
            margin-top: 7px;
            font-size: 25px;
            font-weight: bold;
        }}

        .success {{
            margin-top: 18px;
            padding: 14px;
            background: #eaf8ef;
            border-left: 5px solid #249f56;
            border-radius: 6px;
        }}

        .warning {{
            margin-top: 18px;
            padding: 14px;
            background: #fff5df;
            border-left: 5px solid #e0a119;
            border-radius: 6px;
        }}

        .data-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
            font-size: 14px;
        }}

        .data-table th,
        .data-table td {{
            padding: 10px;
            border: 1px solid #dfe3e8;
            text-align: right;
        }}

        .data-table th {{
            color: white;
            background: #34495e;
        }}

        .data-table td:first-child,
        .data-table th:first-child {{
            text-align: left;
        }}

        img {{
            display: block;
            width: 100%;
            max-width: 1000px;
            margin: 20px auto 0;
            border: 1px solid #e0e4e8;
            border-radius: 8px;
        }}

        .finding {{
            margin: 9px 0;
            padding-left: 12px;
            border-left: 4px solid #748ffc;
        }}

        .missing {{
            color: #b42318;
            font-style: italic;
        }}

        footer {{
            padding: 25px;
            color: #697683;
            text-align: center;
        }}

        code {{
            padding: 2px 5px;
            background: #eef1f4;
            border-radius: 4px;
        }}
    </style>
</head>

<body>
<div class="container">

    <header>
        <h1>Smart TV System Resource and Performance Analysis</h1>
        <p>
            Automated analysis of memory usage during
            Smart TV usage scenarios
        </p>
        <p>Generated at: {generated_at}</p>
    </header>

    <section>
        <h2>Executive Summary</h2>

        <div class="cards">
            <div class="card">
                <div class="label">
                    Home screen average RAM
                </div>
                <div class="value">
                    {home_ram:.2f} MB
                </div>
            </div>

            <div class="card">
                <div class="label">
                    Video playback average RAM
                </div>
                <div class="value">
                    {video_ram:.2f} MB
                </div>
            </div>

            <div class="card">
                <div class="label">
                    RAM increase during video
                </div>
                <div class="value">
                    {video_ram_change:+.2f} MB
                </div>
            </div>

            <div class="card">
                <div class="label">
                    Available memory decrease
                </div>
                <div class="value">
                    {available_drop:.2f} MB
                </div>
            </div>

            <div class="card">
                <div class="label">
                    Memory recovered
                </div>
                <div class="value">
                    {memory_recovered:.2f} MB
                </div>
            </div>

            <div class="card">
                <div class="label">
                    Recovery ratio
                </div>
                <div class="value">
                    {recovery_ratio:.2f}%
                </div>
            </div>
        </div>

        <div class="{recovery_class}">
            <strong>Memory recovery result:</strong>
            {recovery_status}
        </div>
    </section>

    <section>
        <h2>Key Findings</h2>

        <p class="finding">
            Video playback increased average system RAM usage
            by <strong>{video_ram_change:.2f} MB</strong>
            compared with the home screen.
        </p>

        <p class="finding">
            Available memory decreased by
            <strong>{available_drop:.2f} MB</strong>
            during video playback.
        </p>

        <p class="finding">
            Anonymous pages increased by
            <strong>{anon_change:+.2f} MB</strong>
            during video playback.
        </p>

        <p class="finding">
            After video playback, available memory recovery was
            <strong>{memory_recovered:.2f} MB</strong>.
        </p>

        <p class="finding">
            The average RAM difference after video playback,
            compared with the home screen, was
            <strong>{remaining_ram_change:+.2f} MB</strong>.
        </p>

        <p class="finding">
            Process RSS measurements did not explain the complete
            system memory change. This indicates that some memory
            usage may be outside the directly measured user-space
            process RSS values.
        </p>
    </section>

    <section>
        <h2>Scenario Performance Summary</h2>

        {dataframe_to_html(performance_summary)}

        <img
            src="performance_average_ram.png"
            alt="RAM usage by scenario"
        >
    </section>

    <section>
        <h2>Detailed Memory Analysis</h2>

        {dataframe_to_html(memory_summary)}

        <img
            src="memory_detail_comparison.png"
            alt="Detailed memory comparison"
        >
    </section>

    <section>
        <h2>Process Memory Analysis</h2>

        <p>
            Processes with the same name were aggregated, because
            some services run as multiple worker processes.
        </p>

        {dataframe_to_html(process_analysis)}
    </section>

    <section>
        <h2>Conclusion</h2>

        <p>
            The developed analysis tool successfully collected and
            evaluated system-level and process-level memory data for
            multiple Smart TV scenarios.
        </p>

        <p>
            Memory recovery after video playback:
            {recovery_status}
        </p>

        <p>
            Longer and repeated playback tests are recommended
            to verify long-term memory stability.
        </p>
    </section>

    <footer>
        Smart TV Performance Analyzer — Automated Report
    </footer>

</div>
</body>
</html>
"""

    OUTPUT_FILE.write_text(
        html,
        encoding="utf-8",
    )

    print("\nHTML report created:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()

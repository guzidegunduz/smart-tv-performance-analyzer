from pathlib import Path
import subprocess
import sys


PROJECT_DIR = Path(__file__).resolve().parent.parent

ANALYSIS_SCRIPTS = [
    PROJECT_DIR / "scripts" / "analyze.py",
    PROJECT_DIR / "scripts" / "process_analyze.py",
    PROJECT_DIR / "scripts" / "memory_detail_analyze.py",
    PROJECT_DIR / "scripts" / "generate_report.py",
]

def run_script(script_path: Path) -> bool:
    print("\n" + "=" * 60)
    print(f"Running: {script_path.name}")
    print("=" * 60)

    result = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=PROJECT_DIR,
        check=False,
    )

    if result.returncode != 0:
        print(
            f"\nERROR: {script_path.name} failed "
            f"with code {result.returncode}."
        )
        return False

    print(f"\nCompleted: {script_path.name}")
    return True


def main() -> None:
    failed_scripts = []

    for script_path in ANALYSIS_SCRIPTS:
        if not script_path.exists():
            print(f"Missing script: {script_path}")
            failed_scripts.append(script_path.name)
            continue

        if not run_script(script_path):
            failed_scripts.append(script_path.name)

    print("\n" + "=" * 60)

    if failed_scripts:
        print("Analysis completed with errors.")
        print("Failed scripts:")

        for script_name in failed_scripts:
            print(f"- {script_name}")

        sys.exit(1)

    print("ALL ANALYSES COMPLETED SUCCESSFULLY")
    print(f"Reports directory: {PROJECT_DIR / 'reports'}")
    print("=" * 60)


if __name__ == "__main__":
    main()

"""
Main Workflow Automation Script
-------------------------------
Runs the complete Data Cleaning & Reporting Automation pipeline in order:
  1. step1_inspection.py
  2. step2_cleaning.py
  3. step3_validation.py
  4. step4_reporting.py
"""

from pathlib import Path
import subprocess
import sys

PIPELINE_STEPS = [
    ("Data Inspection", "step1_inspection.py"),
    ("Data Cleaning", "step2_cleaning.py"),
    ("Data Validation", "step3_validation.py"),
    ("Automated Reporting & Visualizations", "step4_reporting.py"),
]


def main() -> int:
    project_root = Path(__file__).resolve().parent
    total_steps = len(PIPELINE_STEPS)

    print("Starting Data Cleaning & Reporting Automation Pipeline...")
    print(f"Working Directory: {project_root}")
    print("-" * 60)

    for idx, (label, script_name) in enumerate(PIPELINE_STEPS, start=1):
        script_path = project_root / script_name
        print(f"[{idx}/{total_steps}] Running {label} ({script_name})...")

        if not script_path.exists():
            print(f"ERROR: Script not found: {script_path}", file=sys.stderr)
            return 1

        result = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(project_root),
            check=False,
        )

        if result.returncode != 0:
            print(
                f"ERROR: Step [{idx}/{total_steps}] ({script_name}) failed with exit code {result.returncode}.",
                file=sys.stderr,
            )
            return result.returncode

        print("")

    print("-" * 60)
    print("SUCCESS: All 4 pipeline steps completed without errors.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

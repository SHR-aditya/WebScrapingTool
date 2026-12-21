import os
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime

from config import create_run_directory


# ==========================================
# 1. CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
SOURCE = "BEE"


PIPELINE = [
    {
        "name": "Website Scraping",
        "script": "bee_structured_scraper.py",
        "output": "bee_structured_results.xlsx"
    },
    {
        "name": "PDF Extraction",
        "script": "bee_pdf_extractor.py",
        "output": "bee_pdf_results.xlsx"
    },
    {
        "name": "AI Opportunity Extraction",
        "script": "opportunity_extractor.py",
        "output": "bee_opportunity_results.xlsx"
    },
    {
        "name": "Management Report Generation",
        "script": "report_generator.py",
        "output": "master_opportunity_report.xlsx"
    }
]


# ==========================================
# 2. EXECUTE PIPELINE STAGE
# ==========================================

def run_stage(
    stage,
    stage_number,
    total_stages,
    run_dir
):

    script_path = BASE_DIR / stage["script"]
    output_path = run_dir / stage["output"]

    print("\n" + "=" * 60)
    print(
        f"STAGE {stage_number}/{total_stages}: "
        f"{stage['name']}"
    )
    print("=" * 60, flush=True)

    if not script_path.exists():
        raise FileNotFoundError(
            f"Script not found: {script_path}"
        )

    previous_modified = (
        output_path.stat().st_mtime_ns
        if output_path.exists()
        else None
    )

    start_time = time.perf_counter()

    # Pass the execution folder to the child script
    environment = os.environ.copy()
    environment["PIPELINE_RUN_DIR"] = str(run_dir)

    subprocess.run(
        [sys.executable, "-u", str(script_path)],
        cwd=BASE_DIR,
        env=environment,
        check=True
    )

    # Verify that the expected output was generated
    if not output_path.exists():
        raise RuntimeError(
            f"Output file was not generated: {output_path}"
        )

    current_modified = output_path.stat().st_mtime_ns

    if current_modified == previous_modified:
        raise RuntimeError(
            f"Output file was not updated: {output_path}"
        )

    if output_path.stat().st_size == 0:
        raise RuntimeError(
            f"Output file is empty: {output_path}"
        )

    elapsed = time.perf_counter() - start_time

    print("\nStage completed.")
    print("Output:", output_path)
    print(f"Execution time: {elapsed:.2f} seconds")


# ==========================================
# 3. MAIN PIPELINE
# ==========================================

def main():

    start_time = time.perf_counter()
    completed_stages = 0
    run_dir = None

    print("=" * 60)
    print("GRANT AND AWARD MONITORING PIPELINE")
    print("=" * 60)

    print("Source: Bureau of Energy Efficiency")

    print(
        "Started:",
        datetime.now().strftime("%d-%m-%Y %H:%M:%S")
    )

    try:

        # Create a separate folder for this execution
        run_dir = create_run_directory(SOURCE)

        print("Execution folder:", run_dir)

        for index, stage in enumerate(
            PIPELINE,
            start=1
        ):

            run_stage(
                stage,
                index,
                len(PIPELINE),
                run_dir
            )

            completed_stages += 1

    except Exception as error:

        print("\n" + "=" * 60)
        print("PIPELINE FAILED")
        print("=" * 60)

        print("Error:", error)

        print(
            f"Completed stages: "
            f"{completed_stages}/{len(PIPELINE)}"
        )

        print("Remaining stages were not executed.")

        if run_dir is not None:
            print("Execution folder:", run_dir)
            print("Partial results have been retained.")

        return 1

    elapsed = time.perf_counter() - start_time

    print("\n" + "=" * 60)
    print("PIPELINE EXECUTION COMPLETED")
    print("=" * 60)

    print(
        f"Completed stages: "
        f"{completed_stages}/{len(PIPELINE)}"
    )

    print(f"Total execution time: {elapsed:.2f} seconds")

    print(
        "Finished:",
        datetime.now().strftime("%d-%m-%Y %H:%M:%S")
    )

    print("Execution folder:", run_dir)

    print(
        "Final report:",
        run_dir / PIPELINE[-1]["output"]
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())

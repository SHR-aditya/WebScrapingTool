import os
from pathlib import Path
from datetime import datetime


# ==========================================
# 1. PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
DATA_ROOT = BASE_DIR / "data"


# ==========================================
# 2. CREATE A NEW EXECUTION FOLDER
# ==========================================

def create_run_directory(source="BEE"):

    now = datetime.now()

    date_folder = now.strftime("%Y-%m-%d")
    time_folder = now.strftime("%H-%M-%S")

    source_dir = DATA_ROOT / date_folder / source

    run_dir = source_dir / time_folder

    # Prevent overwriting an existing execution
    counter = 1

    while True:
        try:
            run_dir.mkdir(
                parents=True,
                exist_ok=False
            )
            break

        except FileExistsError:
            run_dir = source_dir / (
                f"{time_folder}_{counter}"
            )
            counter += 1

    return run_dir


# ==========================================
# 3. GET ACTIVE DATA DIRECTORY
# ==========================================

def get_data_directory():

    run_directory = os.getenv("PIPELINE_RUN_DIR")

    if run_directory:
        return Path(run_directory).resolve()

    # Maintain compatibility with standalone scripts
    return DATA_ROOT


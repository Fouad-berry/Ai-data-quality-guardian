import sys
import json
import pandas as pd

from pathlib import Path

# Add project root to Python path
ROOT_DIR = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT_DIR))

from backend.app.services.profiling import DataProfiler


# Load dataset

DATA_PATH = (
    ROOT_DIR / "data" / "raw"
    / "ecommerce_transactions_dirty.csv"
)

df = pd.read_csv(DATA_PATH)


# Run profiler

profiler = DataProfiler()

result = profiler.profile_dataframe(df)


# Display report

print("\n========== DATASET PROFILE ==========\n")

print(
    json.dumps(
        result,
        indent=4,
        ensure_ascii=False
    )
)

print("\n========== END OF REPORT ==========\n")
import sys
import pandas as pd

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT_DIR))

from backend.app.services.validation import DataQualityEngine
from backend.app.services.scoring import QualityScorer


# Load dataset

DATA_PATH = (
    ROOT_DIR / "data" / "raw"
    / "ecommerce_transactions_dirty.csv"
)

df = pd.read_csv(DATA_PATH)


# Run quality engine

engine = DataQualityEngine()

report = engine.validate(df)


# Calculate quality score

scorer = QualityScorer()

result = scorer.calculate(df, report)


# Display results

print("\n========== QUALITY SCORE ==========\n")

print(f"Overall score: {result['overall_score']}/100")

print(f"Status: {result['status']}")

print("\nDimension scores:\n")

for dimension, score in result["dimensions"].items():

    weight = result["weights"][dimension] * 100

    print(f"{dimension.upper():15} {score:6.2f}/100 | Weight: {weight:.0f}%")

print("\n===================================\n")

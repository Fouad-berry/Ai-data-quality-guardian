import sys
import pandas as pd

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT_DIR))

from backend.app.services.validation import DataQualityEngine
from backend.app.services.scoring import QualityScorer
from backend.app.services.ai_explainer import AIExplainer


# Load dataset

DATA_PATH = (
    ROOT_DIR / "data" / "raw"
    / "ecommerce_transactions_dirty.csv"
)

df = pd.read_csv(DATA_PATH)


# Run quality engine

engine = DataQualityEngine()

report = engine.validate(df)


# Calculate score

scorer = QualityScorer()

scoring = scorer.calculate(df, report)


# Generate AI analysis

explainer = AIExplainer()

analysis = explainer.generate_analysis(
    report,
    scoring
)


# Display result

print("\n========== AI DATA QUALITY ANALYSIS ==========\n")

print(analysis)

print("\n==============================================\n")

import sys
import pandas as pd

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT_DIR))

from backend.app.services.validation import DataQualityEngine


# Load dataset

DATA_PATH = (
    ROOT_DIR / "data" / "raw"
    / "ecommerce_transactions_dirty.csv"
)

df = pd.read_csv(DATA_PATH)


# Run quality engine

engine = DataQualityEngine()

report = engine.validate(df)


# Display results

print("\n========== DATA QUALITY REPORT ==========\n")

print(f"Total rows: {report['total_rows']}")

print(f"Total anomalies: {report['total_anomalies']}")

print(f"Affected rows: {report['affected_rows']}")

print("\nSeverity distribution:")

for severity, count in report["severity_distribution"].items():

    print(f"{severity}: {count}")


# Anomalies by type

anomalies_df = pd.DataFrame(report["anomalies"])

if not anomalies_df.empty:

    print("\nAnomalies by type:")

    print(
        anomalies_df["anomaly_type"]
        .value_counts()
        .to_string()
    )

print("\n========== END OF REPORT ==========\n")

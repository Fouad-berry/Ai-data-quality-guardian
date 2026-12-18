import numpy as np
import pandas as pd

from pathlib import Path
from datetime import datetime, timedelta


# ==========================================
# CONFIGURATION
# ==========================================

SEED = 42
NUMBER_OF_TRANSACTIONS = 50_000

rng = np.random.default_rng(SEED)

ROOT_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = ROOT_DIR / "data" / "raw"
SAMPLES_DIR = ROOT_DIR / "data" / "samples"

RAW_DIR.mkdir(parents=True, exist_ok=True)
SAMPLES_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================
# 1. GENERATE CLEAN DATASET
# ==========================================

def generate_clean_dataset(size):

    print("[INFO] Generating clean transactions...")

    start_date = datetime.now() - timedelta(days=730)

    dates = [
        start_date + timedelta(
            days=int(day),
            seconds=int(second)
        )
        for day, second in zip(
            rng.integers(0, 730, size=size),
            rng.integers(0, 86400, size=size)
        )
    ]

    quantity = rng.integers(1, 11, size=size)

    unit_price = np.round(
        rng.uniform(5, 500, size=size),
        2
    )

    total_amount = np.round(
        quantity * unit_price,
        2
    )

    dataset = pd.DataFrame({

        "row_id": np.arange(1, size + 1),

        "transaction_id": [
            f"TXN{i:07d}"
            for i in range(1, size + 1)
        ],

        "customer_id": [
            f"CUST{rng.integers(1, 10001):05d}"
            for _ in range(size)
        ],

        "product_id": [
            f"PROD{rng.integers(1, 1001):04d}"
            for _ in range(size)
        ],

        "transaction_date": [
            date.strftime("%Y-%m-%d %H:%M:%S")
            for date in dates
        ],

        "quantity": quantity,

        "unit_price": unit_price,

        "total_amount": total_amount,

        "payment_method": rng.choice(
            ["CARD", "PAYPAL", "CASH", "BANK_TRANSFER"],
            size=size
        ),

        "country": rng.choice(
            ["France", "Belgium", "Germany", "Spain", "Italy"],
            size=size
        )
    })

    return dataset


# ==========================================
# 2. INJECT DATA QUALITY ISSUES
# ==========================================

def inject_anomalies(dataset):

    print("[INFO] Injecting data anomalies...")

    dirty = dataset.copy()

    ground_truth = []

    def select_rows(rate):

        count = max(1, int(len(dirty) * rate))

        return rng.choice(
            dirty.index.to_numpy(),
            size=count,
            replace=False
        )

    def register_anomaly(indices, anomaly, column):

        for index in indices:

            ground_truth.append({

                "row_id": int(dirty.loc[index, "row_id"]),

                "anomaly_type": anomaly,

                "column_name": column

            })

    # 1. Missing values

    indices = select_rows(0.03)

    dirty.loc[indices, "customer_id"] = np.nan

    register_anomaly(
        indices,
        "MISSING_VALUE",
        "customer_id"
    )

    # 2. Negative quantities

    indices = select_rows(0.003)

    dirty.loc[indices, "quantity"] = -5

    register_anomaly(
        indices,
        "NEGATIVE_QUANTITY",
        "quantity"
    )

    # 3. Extreme prices

    indices = select_rows(0.002)

    dirty.loc[indices, "unit_price"] = 999999

    register_anomaly(
        indices,
        "EXTREME_PRICE",
        "unit_price"
    )

    # 4. Future transaction dates

    indices = select_rows(0.005)

    future_dates = (
        pd.to_datetime(dirty.loc[indices, "transaction_date"])
        + pd.to_timedelta(
            rng.integers(30, 180, size=len(indices)),
            unit="D"
        )
    )

    dirty.loc[indices, "transaction_date"] = (
        future_dates.dt.strftime("%Y-%m-%d %H:%M:%S")
    )

    register_anomaly(
        indices,
        "FUTURE_DATE",
        "transaction_date"
    )

    # 5. Incorrect transaction amounts

    indices = select_rows(0.01)

    dirty.loc[indices, "total_amount"] = (
        dirty.loc[indices, "total_amount"] * 1.5
    ).round(2)

    register_anomaly(
        indices,
        "INCORRECT_AMOUNT",
        "total_amount"
    )

    # 6. Invalid payment methods

    indices = select_rows(0.005)

    dirty.loc[indices, "payment_method"] = "UNKNOWN"

    register_anomaly(
        indices,
        "INVALID_CATEGORY",
        "payment_method"
    )

    # 7. Duplicate transactions

    duplicate_count = int(len(dirty) * 0.01)

    duplicates = dirty.sample(
        n=duplicate_count,
        random_state=SEED
    ).copy()

    duplicates["row_id"] = np.arange(
        dirty["row_id"].max() + 1,
        dirty["row_id"].max() + duplicate_count + 1
    )

    for row_id in duplicates["row_id"]:

        ground_truth.append({

            "row_id": int(row_id),

            "anomaly_type": "DUPLICATE",

            "column_name": "transaction_id"

        })

    dirty = pd.concat(
        [dirty, duplicates],
        ignore_index=True
    )

    labels = pd.DataFrame(ground_truth)

    return dirty, labels


# ==========================================
# 3. MAIN EXECUTION
# ==========================================

def main():

    print("\n===================================")
    print(" AI DATA QUALITY GUARDIAN")
    print(" SYNTHETIC DATA GENERATOR")
    print("===================================\n")

    clean_dataset = generate_clean_dataset(
        NUMBER_OF_TRANSACTIONS
    )

    dirty_dataset, labels = inject_anomalies(
        clean_dataset
    )

    # Save clean dataset

    clean_path = (
        SAMPLES_DIR / "ecommerce_transactions_clean.csv"
    )

    clean_dataset.to_csv(
        clean_path,
        index=False
    )

    # Save dirty dataset

    dirty_path = (
        RAW_DIR / "ecommerce_transactions_dirty.csv"
    )

    dirty_dataset.to_csv(
        dirty_path,
        index=False
    )

    # Save anomaly ground truth

    labels_path = (
        SAMPLES_DIR / "anomaly_ground_truth.csv"
    )

    labels.to_csv(
        labels_path,
        index=False
    )

    print("\n[INFO] Generation completed!")

    print(f"\nClean dataset: {len(clean_dataset)} rows")

    print(f"Dirty dataset: {len(dirty_dataset)} rows")

    print(f"Injected anomalies: {len(labels)}")

    print("\nGenerated files:")

    print(clean_path)

    print(dirty_path)

    print(labels_path)

    print("\n===================================\n")


if __name__ == "__main__":

    main()
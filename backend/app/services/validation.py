import pandas as pd

from typing import Any


class DataQualityEngine:

    def __init__(self):

        self.allowed_payment_methods = {
            "CARD",
            "PAYPAL",
            "CASH",
            "BANK_TRANSFER"
        }

        self.max_unit_price = 500

        self.anomalies = []

    def add_anomaly(
        self,
        row_id: Any,
        column: str,
        anomaly_type: str,
        severity: str,
        message: str
    ):

        self.anomalies.append({

            "row_id": int(row_id),

            "column": column,

            "anomaly_type": anomaly_type,

            "severity": severity,

            "message": message

        })

    def validate(self, df: pd.DataFrame) -> dict:

        if df.empty:
            raise ValueError("Cannot validate an empty dataset.")

        required_columns = {
            "row_id",
            "transaction_id",
            "customer_id",
            "transaction_date",
            "quantity",
            "unit_price",
            "total_amount",
            "payment_method"
        }

        missing_columns = required_columns - set(df.columns)

        if missing_columns:
            raise ValueError(
                f"Missing required columns: {sorted(missing_columns)}"
            )

        self.anomalies = []

        # ==================================
        # 1. COMPLETENESS
        # ==================================

        for column in df.columns:

            missing_rows = df[df[column].isna()]

            for _, row in missing_rows.iterrows():

                self.add_anomaly(
                    row["row_id"],
                    column,
                    "MISSING_VALUE",
                    "MEDIUM",
                    f"Missing value detected in {column}."
                )

        # ==================================
        # 2. UNIQUENESS
        # ==================================

        duplicates = df[
            df.duplicated(
                subset=["transaction_id"],
                keep="first"
            )
        ]

        for _, row in duplicates.iterrows():

            self.add_anomaly(
                row["row_id"],
                "transaction_id",
                "DUPLICATE",
                "HIGH",
                "Duplicate transaction identifier detected."
            )

        # ==================================
        # 3. VALIDITY
        # ==================================

        # Negative quantities

        invalid_quantities = df[
            df["quantity"].notna()
            & (df["quantity"] <= 0)
        ]

        for _, row in invalid_quantities.iterrows():

            self.add_anomaly(
                row["row_id"],
                "quantity",
                "INVALID_QUANTITY",
                "CRITICAL",
                "Quantity must be greater than zero."
            )

        # Invalid prices

        invalid_prices = df[
            df["unit_price"].notna()
            & (df["unit_price"] <= 0)
        ]

        for _, row in invalid_prices.iterrows():

            self.add_anomaly(
                row["row_id"],
                "unit_price",
                "INVALID_PRICE",
                "HIGH",
                "Unit price must be greater than zero."
            )

        # Extreme prices

        extreme_prices = df[
            df["unit_price"].notna()
            & (df["unit_price"] > self.max_unit_price)
        ]

        for _, row in extreme_prices.iterrows():

            self.add_anomaly(
                row["row_id"],
                "unit_price",
                "EXTREME_PRICE",
                "HIGH",
                "Unit price exceeds the allowed threshold."
            )

        # Invalid payment methods

        invalid_payments = df[
            ~df["payment_method"].isin(
                self.allowed_payment_methods
            )
        ]

        for _, row in invalid_payments.iterrows():

            self.add_anomaly(
                row["row_id"],
                "payment_method",
                "INVALID_CATEGORY",
                "MEDIUM",
                "Unsupported payment method."
            )

        # ==================================
        # 4. CONSISTENCY
        # ==================================

        expected_amount = (
            df["quantity"] * df["unit_price"]
        )

        inconsistent_amounts = df[
            df["quantity"].notna()
            & df["unit_price"].notna()
            & df["total_amount"].notna()
            & (
                (expected_amount - df["total_amount"]).abs()
                > 0.01
            )
        ]

        for _, row in inconsistent_amounts.iterrows():

            self.add_anomaly(
                row["row_id"],
                "total_amount",
                "INCONSISTENT_AMOUNT",
                "HIGH",
                "Total amount does not match quantity * unit_price."
            )

        # ==================================
        # 5. DATE VALIDATION
        # ==================================

        dates = pd.to_datetime(
            df["transaction_date"],
            errors="coerce"
        )

        invalid_dates = df[dates.isna()]

        for _, row in invalid_dates.iterrows():

            self.add_anomaly(
                row["row_id"],
                "transaction_date",
                "INVALID_DATE",
                "HIGH",
                "Invalid transaction date."
            )

        future_dates = df[
            dates.notna() & (dates > pd.Timestamp.now())
        ]

        for _, row in future_dates.iterrows():

            self.add_anomaly(
                row["row_id"],
                "transaction_date",
                "FUTURE_DATE",
                "HIGH",
                "Transaction date cannot be in the future."
            )

        # ==================================
        # 6. GENERATE REPORT
        # ==================================

        anomalies_df = pd.DataFrame(self.anomalies)

        severity_counts = {
            "CRITICAL": 0,
            "HIGH": 0,
            "MEDIUM": 0,
            "LOW": 0
        }

        if not anomalies_df.empty:

            severity_counts.update(
                anomalies_df["severity"].value_counts().to_dict()
            )

        return {

            "total_rows": int(len(df)),

            "total_anomalies": len(self.anomalies),

            "affected_rows": (
                int(anomalies_df["row_id"].nunique())
                if not anomalies_df.empty
                else 0
            ),

            "severity_distribution": severity_counts,

            "anomalies": self.anomalies

        }

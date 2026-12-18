import pandas as pd

from typing import Any


class DataProfiler:
    """
    Analyze a dataset and generate a statistical profile.
    """

    @staticmethod
    def profile_dataframe(df: pd.DataFrame) -> dict[str, Any]:

        if df.empty:
            raise ValueError("Cannot profile an empty dataset.")

        columns_profile = {}

        for column in df.columns:

            series = df[column]

            missing_count = int(series.isna().sum())

            unique_count = int(series.nunique())

            profile = {

                "data_type": str(series.dtype),

                "total_values": int(len(series)),

                "missing_values": missing_count,

                "missing_percentage": round(
                    (missing_count / len(series)) * 100, 2
                ),

                "unique_values": unique_count,

                "uniqueness_percentage": round(
                    (unique_count / len(series)) * 100, 2
                ),

                "is_constant": unique_count <= 1

            }

            # Numeric statistics

            if pd.api.types.is_numeric_dtype(series):

                profile["statistics"] = {

                    "min": self_safe(series.min()),

                    "max": self_safe(series.max()),

                    "mean": self_safe(series.mean()),

                    "median": self_safe(series.median()),

                    "std": self_safe(series.std())

                }

            # Categorical statistics

            elif (
                pd.api.types.is_object_dtype(series)
                or pd.api.types.is_string_dtype(series)
            ):

                profile["top_values"] = (
                    series.value_counts()
                    .head(5)
                    .to_dict()
                )

            columns_profile[column] = profile

        return {

            "dataset": {

                "total_rows": int(len(df)),

                "total_columns": int(len(df.columns)),

                "total_cells": int(df.size),

                "duplicate_rows": int(df.duplicated().sum()),

                "memory_usage_bytes": int(
                    df.memory_usage(deep=True).sum()
                )

            },

            "columns": columns_profile

        }


def self_safe(value):

    if pd.isna(value):
        return None

    return float(value)

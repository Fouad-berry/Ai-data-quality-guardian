class QualityScorer:

    WEIGHTS = {
        "completeness": 0.25,
        "uniqueness": 0.20,
        "validity": 0.25,
        "consistency": 0.20,
        "timeliness": 0.10
    }

    DIMENSION_RULES = {

        "completeness": [
            "MISSING_VALUE"
        ],

        "uniqueness": [
            "DUPLICATE"
        ],

        "validity": [
            "INVALID_QUANTITY",
            "INVALID_PRICE",
            "EXTREME_PRICE",
            "INVALID_CATEGORY"
        ],

        "consistency": [
            "INCONSISTENT_AMOUNT"
        ],

        "timeliness": [
            "FUTURE_DATE",
            "INVALID_DATE"
        ]

    }

    def calculate(self, df, report):

        total_rows = len(df)

        if total_rows == 0:
            raise ValueError("Cannot score an empty dataset.")

        anomalies = report["anomalies"]

        scores = {}

        for dimension, rules in self.DIMENSION_RULES.items():

            affected_rows = {

                anomaly["row_id"]

                for anomaly in anomalies

                if anomaly["anomaly_type"] in rules

            }

            error_rate = len(affected_rows) / total_rows

            score = max(0, 100 * (1 - error_rate))

            scores[dimension] = round(score, 2)

        overall_score = sum(

            scores[dimension] * weight

            for dimension, weight in self.WEIGHTS.items()

        )

        overall_score = round(overall_score, 2)

        if overall_score >= 95:
            status = "EXCELLENT"

        elif overall_score >= 85:
            status = "GOOD"

        elif overall_score >= 70:
            status = "WARNING"

        else:
            status = "CRITICAL"

        return {

            "overall_score": overall_score,

            "status": status,

            "dimensions": scores,

            "weights": self.WEIGHTS

        }

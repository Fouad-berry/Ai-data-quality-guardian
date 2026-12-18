import os
import json

from dotenv import load_dotenv
from google import genai


class AIExplainer:

    def __init__(self):

        load_dotenv()

        api_key = os.getenv("GEMINI_API_KEY")

        self.model = os.getenv(
            "GEMINI_MODEL",
            "gemini-2.5-flash"
        )

        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing.")

        self.client = genai.Client(
            api_key=api_key
        )

    def generate_analysis(self, report, scoring):

        context = {

            "dataset": {
                "total_rows": report["total_rows"],
                "total_anomalies": report["total_anomalies"],
                "affected_rows": report["affected_rows"]
            },

            "severity_distribution": report[
                "severity_distribution"
            ],

            "quality_score": scoring["overall_score"],

            "status": scoring["status"],

            "dimensions": scoring["dimensions"]

        }

        prompt = f"""
You are a senior Data Quality Engineer.

Analyze the following data quality report.

REPORT:
{json.dumps(context, indent=2)}

Your tasks:

1. Explain the overall data quality.
2. Identify the most important problems.
3. Explain their potential business impact.
4. Suggest practical corrective actions.
5. Prioritize recommendations.

IMPORTANT:
- Only use information present in the report.
- Never invent statistics.
- Clearly distinguish detected facts from hypotheses.
- Respond in French.
- Use clear professional language.
"""

        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt
        )

        return response.text

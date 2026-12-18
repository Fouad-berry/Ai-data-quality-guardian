import io
import logging
from collections import Counter

import pandas as pd

from fastapi import FastAPI, UploadFile, File, HTTPException

from backend.app.services.profiling import DataProfiler
from backend.app.services.validation import DataQualityEngine
from backend.app.services.scoring import QualityScorer
from backend.app.services.ai_explainer import AIExplainer


# ==========================================
# CONFIGURATION
# ==========================================

logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Data Quality Guardian",
    description="Intelligent Data Quality Monitoring Platform",
    version="1.0.0"
)

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/")
def root():

    return {
        "application": "AI Data Quality Guardian",
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/health")
def health():

    return {
        "status": "healthy"
    }


# ==========================================
# DATA ANALYSIS ENDPOINT
# ==========================================

@app.post("/api/v1/analyze")
def analyze_dataset(file: UploadFile = File(...)):

    logger.info("Starting dataset analysis: %s", file.filename)

    # 1. Validate file

    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Only CSV files are supported."
        )

    try:

        # 2. Read uploaded file

        content = file.file.read(MAX_FILE_SIZE + 1)

        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File exceeds the 50 MB limit."
            )

        if not content:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty."
            )

        df = pd.read_csv(io.BytesIO(content))

        if df.empty:
            raise HTTPException(
                status_code=400,
                detail="The CSV contains no data rows."
            )

        if len(df.columns) != len(set(df.columns)):
            raise HTTPException(
                status_code=400,
                detail="The CSV contains duplicate column names."
            )

        logger.info(
            "Dataset loaded: %s rows, %s columns",
            len(df),
            len(df.columns)
        )

        # 3. Data profiling

        profiler = DataProfiler()

        profiling_report = profiler.profile_dataframe(df)

        # 4. Data quality validation

        quality_engine = DataQualityEngine()

        quality_report = quality_engine.validate(df)

        # 5. Quality scoring

        scorer = QualityScorer()

        scoring_report = scorer.calculate(
            df,
            quality_report
        )

        # 6. Anomaly aggregation

        anomalies = quality_report["anomalies"]

        anomaly_counts = Counter(
            anomaly["anomaly_type"]
            for anomaly in anomalies
        )

        anomaly_summary = dict(anomaly_counts)

        # 7. AI analysis

        ai_analysis = None
        ai_status = "success"

        try:

            explainer = AIExplainer()

            ai_analysis = explainer.generate_analysis(
                quality_report,
                scoring_report
            )

        except Exception:

            logger.exception("AI analysis failed")

            ai_status = "unavailable"

        # 8. Build response

        response = {

            "filename": file.filename,

            "dataset": profiling_report["dataset"],

            "profiling": profiling_report["columns"],

            "quality": {

                "total_anomalies": quality_report["total_anomalies"],

                "affected_rows": quality_report["affected_rows"],

                "severity_distribution": (
                    quality_report["severity_distribution"]
                ),

                "anomaly_summary": anomaly_summary,

                "anomaly_samples": anomalies[:100]

            },

            "scoring": scoring_report,

            "ai": {

                "status": ai_status,

                "analysis": ai_analysis

            }

        }

        logger.info(
            "Analysis completed successfully: %s",
            file.filename
        )

        return response

    except HTTPException:
        raise

    except pd.errors.EmptyDataError:

        raise HTTPException(
            status_code=400,
            detail="The uploaded CSV is empty or invalid."
        )

    except pd.errors.ParserError:

        raise HTTPException(
            status_code=400,
            detail="Unable to parse the CSV file."
        )

    except UnicodeDecodeError:

        raise HTTPException(
            status_code=400,
            detail="Unsupported file encoding. Please use UTF-8."
        )

    except ValueError as error:

        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    except Exception:

        logger.exception("Dataset analysis failed")

        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred during analysis."
        )

    finally:

        file.file.close()
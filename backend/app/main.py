import io
import logging
from collections import Counter
from datetime import datetime, timezone
from uuid import UUID

import pandas as pd

from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.analysis import Analysis
from backend.app.models.anomaly import Anomaly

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

MAX_FILE_SIZE = 50 * 1024 * 1024


# ==========================================
# JSON SERIALIZATION HELPER
# ==========================================

def convert_to_python(value):
    """
    Convertit les types Pandas/NumPy en types Python
    compatibles avec JSON et PostgreSQL JSONB.
    """

    if isinstance(value, dict):
        return {
            str(key): convert_to_python(val)
            for key, val in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [convert_to_python(item) for item in value]

    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()

    if hasattr(value, "item"):
        return convert_to_python(value.item())

    if pd.isna(value):
        return None

    return value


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
    return {"status": "healthy"}


# ==========================================
# DATA ANALYSIS ENDPOINT
# ==========================================

@app.post("/api/v1/analyze")
def analyze_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):

    logger.info("Starting dataset analysis: %s", file.filename)

    try:

        # 1. Validate file

        if not file.filename or not file.filename.lower().endswith(".csv"):
            raise HTTPException(
                status_code=400,
                detail="Only CSV files are supported."
            )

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

        # ======================================
        # 8. SAVE ANALYSIS IN POSTGRESQL
        # ======================================

        analysis = Analysis(

            filename=file.filename,

            total_rows=len(df),

            total_columns=len(df.columns),

            total_anomalies=quality_report["total_anomalies"],

            affected_rows=quality_report["affected_rows"],

            quality_score=scoring_report["overall_score"],

            status=scoring_report["status"],

            profiling=convert_to_python({
                "dataset": profiling_report["dataset"],
                "columns": profiling_report["columns"]
            }),

            scoring=convert_to_python(scoring_report),

            ai_analysis=ai_analysis

        )

        # Add the analysis to the current transaction
        db.add(analysis)

        # Generate its UUID before creating anomaly records
        db.flush()

        # Create anomaly records linked to this analysis
        anomaly_records = [

            Anomaly(
                analysis_id=analysis.id,
                row_id=int(anomaly["row_id"]),
                column=str(anomaly["column"]),
                anomaly_type=str(anomaly["anomaly_type"]),
                severity=str(anomaly["severity"]),
                message=str(anomaly["message"])
            )

            for anomaly in anomalies

        ]

        db.add_all(anomaly_records)

        # Commit analysis and anomalies together
        db.commit()

        logger.info(
            "Analysis saved in PostgreSQL: %s",
            analysis.id
        )

        # ======================================
        # 9. BUILD RESPONSE
        # ======================================

        response = {

            "analysis_id": str(analysis.id),

            "created_at": analysis.created_at.isoformat(),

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
        db.rollback()
        raise

    except pd.errors.EmptyDataError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="The uploaded CSV is empty or invalid."
        )

    except pd.errors.ParserError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Unable to parse the CSV file."
        )

    except UnicodeDecodeError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Unsupported file encoding. Please use UTF-8."
        )

    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    except Exception:
        db.rollback()
        logger.exception("Dataset analysis failed")

        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred during analysis."
        )

    finally:
        file.file.close()
import io
import logging
from collections import Counter
from datetime import datetime
from uuid import UUID

import pandas as pd

from fastapi import FastAPI, UploadFile, File, HTTPException, Depends, Query
from sqlalchemy import func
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

    return {
        "status": "healthy"
    }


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

        # 8. Create analysis record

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

        db.add(analysis)

        # Generate the analysis UUID

        db.flush()

        # 9. Create anomaly records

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

        # Save everything in one transaction

        db.commit()

        logger.info(
            "Analysis saved in PostgreSQL: %s",
            analysis.id
        )

        # 10. Build response

        return {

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


# ==========================================
# ANALYSIS HISTORY
# ==========================================

@app.get("/api/v1/analyses")
def get_analyses(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db)
):

    total = db.query(func.count(Analysis.id)).scalar()

    analyses = (
        db.query(Analysis)
        .order_by(Analysis.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return {

        "total": total,

        "limit": limit,

        "offset": offset,

        "results": [

            {
                "id": str(analysis.id),
                "filename": analysis.filename,
                "total_rows": analysis.total_rows,
                "total_columns": analysis.total_columns,
                "total_anomalies": analysis.total_anomalies,
                "affected_rows": analysis.affected_rows,
                "quality_score": analysis.quality_score,
                "status": analysis.status,
                "created_at": analysis.created_at.isoformat()
            }

            for analysis in analyses

        ]

    }


# ==========================================
# ANALYSIS DETAIL
# ==========================================

@app.get("/api/v1/analyses/{analysis_id}")
def get_analysis(
    analysis_id: UUID,
    db: Session = Depends(get_db)
):

    analysis = (
        db.query(Analysis)
        .filter(Analysis.id == analysis_id)
        .first()
    )

    if not analysis:

        raise HTTPException(
            status_code=404,
            detail="Analysis not found."
        )

    return {

        "id": str(analysis.id),

        "filename": analysis.filename,

        "total_rows": analysis.total_rows,

        "total_columns": analysis.total_columns,

        "total_anomalies": analysis.total_anomalies,

        "affected_rows": analysis.affected_rows,

        "quality_score": analysis.quality_score,

        "status": analysis.status,

        "profiling": analysis.profiling,

        "scoring": analysis.scoring,

        "ai_analysis": analysis.ai_analysis,

        "created_at": analysis.created_at.isoformat()

    }


# ==========================================
# ANALYSIS ANOMALIES
# ==========================================

@app.get("/api/v1/analyses/{analysis_id}/anomalies")
def get_analysis_anomalies(
    analysis_id: UUID,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db)
):

    analysis = (
        db.query(Analysis)
        .filter(Analysis.id == analysis_id)
        .first()
    )

    if not analysis:

        raise HTTPException(
            status_code=404,
            detail="Analysis not found."
        )

    total = (
        db.query(func.count(Anomaly.id))
        .filter(Anomaly.analysis_id == analysis_id)
        .scalar()
    )

    anomalies = (
        db.query(Anomaly)
        .filter(Anomaly.analysis_id == analysis_id)
        .order_by(Anomaly.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return {

        "analysis_id": str(analysis_id),

        "total": total,

        "limit": limit,

        "offset": offset,

        "results": [

            {
                "id": anomaly.id,
                "row_id": anomaly.row_id,
                "column": anomaly.column,
                "anomaly_type": anomaly.anomaly_type,
                "severity": anomaly.severity,
                "message": anomaly.message
            }

            for anomaly in anomalies

        ]

    }
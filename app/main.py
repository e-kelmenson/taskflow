from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.logging_config import configure_logging
from app.routes.jobs import router as jobs_router
from app.routes.metrics import router as metrics_router



configure_logging()

app = FastAPI()

app.include_router(jobs_router, prefix="/jobs", tags=["jobs"])
app.include_router(metrics_router, prefix="/metrics", tags=["metrics"])

@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/ready")
def readiness_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        # Keep credentials and internal connection details out of the response
        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        )


    return {"status": "ready"}
import logging
import secrets
import threading

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db import get_db
from app.schemas import IngestRequest, IngestResult
from app.services.geocoding.job import run_geocoding_job
from app.services.ingest import upsert_events


def require_ingest_token(x_ingest_token: str | None = Header(default=None)) -> None:
    """Reject the request unless X-Ingest-Token matches the configured shared secret."""
    expected = settings.ingest_token
    if not expected or not x_ingest_token:
        raise HTTPException(status_code=401, detail="Invalid or missing ingest token")
    if not secrets.compare_digest(x_ingest_token.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Invalid or missing ingest token")


logger = logging.getLogger(__name__)

# Held while a geocoding run is in progress, keeping the Nominatim 1 req/s limit global.
_geocoding_lock = threading.Lock()

router = APIRouter(prefix="/api/ingest", tags=["ingest"])


@router.post("/events", response_model=IngestResult, dependencies=[Depends(require_ingest_token)])
def ingest_events(payload: IngestRequest, db: Session = Depends(get_db)) -> IngestResult:
    """Batch upsert of scraped events, keyed by (source_name, external_id)."""
    return upsert_events(db, payload.events)


def _geocode_in_background() -> None:
    """Run the geocoding job; the caller already holds the lock, released here."""
    try:
        run_geocoding_job()
    except Exception:
        logger.exception("Background geocoding failed")
    finally:
        _geocoding_lock.release()


@router.post("/geocode", status_code=202, dependencies=[Depends(require_ingest_token)])
def trigger_geocoding(background_tasks: BackgroundTasks) -> dict[str, str]:
    """Start geocoding of events without coordinates in the background.

    Returns `started`, or `already_running` if a run is still in progress.
    """
    if not _geocoding_lock.acquire(blocking=False):
        return {"status": "already_running"}
    background_tasks.add_task(_geocode_in_background)
    return {"status": "started"}

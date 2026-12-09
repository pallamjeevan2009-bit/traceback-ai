import logging

from fastapi import BackgroundTasks

from app.agents.orchestrator import AgentOrchestrator
from app.core.config import get_settings
from app.database.session import SessionLocal
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def process_report_pipeline_task(self, report_type: str, report_id: str) -> dict:
    db = SessionLocal()
    try:
        orchestrator = AgentOrchestrator()
        return orchestrator.process_submitted_report(db, report_type, report_id)
    finally:
        db.close()


def _run_in_local_background(report_type: str, report_id: str) -> None:
    db = SessionLocal()
    try:
        orchestrator = AgentOrchestrator()
        orchestrator.process_submitted_report(db, report_type, report_id)
    except Exception as exc:
        logger.exception("Background pipeline error for %s:%s - %s", report_type, report_id, exc)
    finally:
        db.close()


def enqueue_report_pipeline(
    background_tasks: BackgroundTasks,
    report_type: str,
    report_id: str,
) -> str:
    settings = get_settings()
    if settings.USE_CELERY:
        try:
            task = process_report_pipeline_task.delay(report_type, report_id)
            return f"celery:{task.id}"
        except Exception as exc:
            logger.warning("Celery unavailable (%s); running via FastAPI BackgroundTasks.", exc)
    background_tasks.add_task(_run_in_local_background, report_type, report_id)
    return "background_task"

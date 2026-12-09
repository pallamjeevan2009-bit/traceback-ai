from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "traceback_ai",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_time_limit=120,
    task_soft_time_limit=90,
)

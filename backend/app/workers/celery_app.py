"""Celery application placeholder for Stage 1+ background jobs.

Broker and backend are Redis. No tasks registered in Stage 0.
Stage 1 will add: document conversion, preprocessing tasks.
"""

import logging

from celery import Celery

from app.core.config import settings

logger = logging.getLogger("land_record.workers")

celery_app = Celery(
    "land_record",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,
    task_soft_time_limit=240,
)

logger.debug("Celery app initialized broker=%s", settings.celery_broker_url)


# Example placeholder (do not register until Stage 1):
# @celery_app.task(name="health.ping")
# def ping() -> str:
#     return "pong"

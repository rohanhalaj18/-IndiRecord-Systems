"""Background jobs placeholder.

Redis + Celery have been removed as per current requirements.
This module is kept as a stub so future stages can re-enable jobs
without changing imports. Stage 1+ will decide between:

- Simple FastAPI BackgroundTasks (no extra infra)
- Re-introducing Celery + Redis / MongoDB as broker
- Or using MongoDB-backed queues

No tasks registered in Stage 0.
"""

import logging

logger = logging.getLogger("land_record.workers")

# Stub — no broker configured
celery_app = None  # type: ignore

logger.debug("Background workers disabled (Redis/Celery removed). Using sync processing for prototype.")

# Future example:
# from fastapi import BackgroundTasks
# def process_document(document_id: str) -> None:
#     logger.info("processing document %s", document_id)

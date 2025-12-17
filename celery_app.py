"""
Celery configuration for background task processing.
"""

from celery import Celery
import os

# Create Celery instance
celery_app = Celery(
    'resume_checker',
    broker=os.environ.get('CELERY_BROKER_URL', 'redis://localhost:6379/0'),
    backend=os.environ.get('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')
)

# Celery configuration
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes max per task
    worker_prefetch_multiplier=4,  # Worker pool configuration
    worker_max_tasks_per_child=1000,  # Restart workers after processing 1000 tasks
)

# Import tasks to register them with Celery
# This must be done AFTER creating celery_app
import tasks  # noqa: F401


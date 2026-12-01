import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "prajanix.settings")
app = Celery("prajanix")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
app.conf.beat_schedule = {
    "expire-stale-payments": {"task": "ration.tasks.expire_payments", "schedule": 60.0},
    "check-sla-escalations": {"task": "complaints.tasks.check_sla", "schedule": 300.0},
    "expire-old-tokens": {"task": "ration.tasks.expire_tokens", "schedule": crontab(hour=0, minute=10)},
}

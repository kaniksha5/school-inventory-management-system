import os
from celery import Celery
from sqlalchemy import select
from .db import Session
from .models import Item
from .forecasting import forecast_item

redis_url = os.environ.get("REDIS_URL","redis://localhost:6379/0")
celery = Celery("inventory", broker=redis_url, backend=redis_url)
celery.conf.update(
    task_default_queue="school_inventory",
    task_track_started=True,
    task_publish_retry=False,
    broker_connection_timeout=3,
    redis_socket_connect_timeout=3,
    redis_socket_timeout=3,
    result_expires=86400,
)
celery.conf.beat_schedule = {"daily-forecast": {"task":"inventory.forecast", "schedule":86400.0}}

@celery.task(name="inventory.ping")
def worker_ping():
    return {"status":"ready"}

@celery.task(name="inventory.forecast")
def run_forecasts():
    with Session.begin() as db:
        return [forecast_item(db,i)["item_id"] for i in db.scalars(select(Item))]


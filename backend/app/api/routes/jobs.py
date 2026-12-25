from fastapi import APIRouter, Depends, HTTPException
from ...models import User
from ...security import current_user, require_roles

router = APIRouter()

@router.post("/api/jobs/forecasts", status_code=202)
def queue_forecasts(user: User = Depends(current_user)):
    require_roles(user, "Administrator")
    from ...worker import run_forecasts
    from kombu.exceptions import OperationalError
    from redis.exceptions import RedisError
    try:
        job = run_forecasts.apply_async()
        return {"job_id":job.id,"status":"PENDING"}
    except (OperationalError, RedisError, OSError):
        raise HTTPException(503,"Forecast queue is unavailable")

@router.get("/api/jobs/{job_id}")
def job_status(job_id: str, user: User = Depends(current_user)):
    require_roles(user, "Administrator")
    from ...worker import celery
    from redis.exceptions import RedisError
    try:
        job = celery.AsyncResult(job_id)
        state = job.state
        response = {"job_id":job_id,"status":state}
        if state == "SUCCESS":
            response["result"] = job.result
        elif state == "FAILURE":
            response["error"] = "Forecast job failed. See worker logs for details."
        return response
    except (RedisError, OSError):
        raise HTTPException(503,"Forecast status is unavailable")

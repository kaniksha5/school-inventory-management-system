from fastapi import HTTPException
from sqlalchemy import inspect, select

def serialize(obj):
    return {c.key: getattr(obj,c.key) for c in inspect(obj).mapper.column_attrs}

def require(db, model, id, lock=False):
    query = select(model).where(model.id == id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    obj = db.scalar(query)
    if obj is None:
        raise HTTPException(404, "Record not found")
    return obj

# utils.py
from datetime import datetime, timedelta
from bson import ObjectId

def now_utc():
    return datetime.utcnow()

def add_days(dt, days: int):
    return dt + timedelta(days=days)

def to_oid(id_str: str):
    return ObjectId(id_str)

def oid_str(oid):
    return str(oid)

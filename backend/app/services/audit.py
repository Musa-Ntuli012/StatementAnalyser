"""Append-only, hash-chained audit events. Metadata must never contain personal data."""
import hashlib
import json
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditEvent


async def record_audit(db:AsyncSession,*,user_id:UUID,event_type:str,target_type:str|None=None,target_id:UUID|None=None,metadata:dict[str,object]|None=None)->AuditEvent:
    previous=await db.scalar(select(AuditEvent).where(AuditEvent.user_id==user_id).order_by(AuditEvent.created_at.desc()).limit(1))
    safe_metadata=metadata or {}; canonical=json.dumps({"user_id":str(user_id),"event_type":event_type,"target_type":target_type,"target_id":str(target_id) if target_id else None,"metadata":safe_metadata,"previous_hash":previous.event_hash if previous else None},sort_keys=True,separators=(",",":"))
    digest=hashlib.sha256(canonical.encode()).hexdigest()
    event=AuditEvent(user_id=user_id,event_type=event_type,target_type=target_type,target_id=target_id,metadata_json=safe_metadata,previous_hash=previous.event_hash if previous else None,event_hash=digest);db.add(event);return event

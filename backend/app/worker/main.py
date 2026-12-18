"""PostgreSQL-backed worker with explicitly allow-listed handlers."""
import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID

import structlog
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.db.models import ImportRow, Session, StatementImport
from app.db.session import SessionFactory
from app.services.categorisation import categorise_transactions
from app.services.jobs import claim_next
from app.services.login_protection import clear_old_attempts
from app.services.model import retrain

log=structlog.get_logger();settings=get_settings()
async def maintenance()->None:
    async with SessionFactory() as db:
        cutoff=datetime.now(UTC)-timedelta(hours=24)
        completed_imports=select(StatementImport.id).where(StatementImport.updated_at<cutoff,StatementImport.status.in_(["confirmed","rolled_back","failed"]))
        await db.execute(delete(ImportRow).where(ImportRow.import_id.in_(completed_imports)))
        await db.execute(delete(StatementImport).where(StatementImport.updated_at<cutoff,StatementImport.status.in_(["uploaded","previewed"])))
        await db.execute(delete(Session).where(Session.expires_at<datetime.now(UTC)))
        await clear_old_attempts(db)
        await db.commit()
async def run_once()->bool:
    async with SessionFactory() as db:
        job=await claim_next(db)
        if job is None:return False
        try:
            if job.kind=="categorise_import":
                import_id=UUID(str(job.payload["import_id"]));changed=await categorise_transactions(db,user_id=job.user_id,import_id=import_id);job.result={"transactions_processed":changed}
            elif job.kind=="retrain_model":
                version=await retrain(db,user_id=job.user_id,model_dir=settings.model_dir);job.result={"model_version":version.version}
            elif job.kind=="maintenance":
                await maintenance();job.result={"ok":True}
            else:raise ValueError("unsupported_job_kind")
            job.status="completed";job.progress=100;job.finished_at=datetime.now(UTC);await db.commit()
        except Exception:
            await db.rollback();job.status="failed";job.error_code="job_failed";job.finished_at=datetime.now(UTC);await db.commit();log.exception("job_failed",job_id=str(job.id),kind=job.kind)
        return True
async def main()->None:
    last_maintenance=datetime.min.replace(tzinfo=UTC)
    while True:
        if datetime.now(UTC)-last_maintenance>timedelta(hours=1):
            await maintenance();last_maintenance=datetime.now(UTC)
        if not await run_once():await asyncio.sleep(1)
if __name__=="__main__":asyncio.run(main())

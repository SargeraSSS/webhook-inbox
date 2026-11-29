from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from sqlalchemy.ext.asyncio import AsyncSession

from webhook_inbox.db import Base, Inbox, engine, get_session


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(lifespan=lifespan)


@app.post("/inboxes", status_code=201)
async def inbox(session: AsyncSession = Depends(get_session)):
    new_inbox = Inbox()
    session.add(new_inbox)
    await session.commit()
    return {"id": new_inbox.id, "url": f"/hook/{new_inbox.id}"}

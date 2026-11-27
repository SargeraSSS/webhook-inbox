import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI

from webhook_inbox.db import Base, engine

app = FastAPI()


@asynccontextmanager
async def lifespan(app, FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


@app.post("/inboxes")
async def inbox():
    return

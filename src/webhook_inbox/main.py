import secrets
import string
from contextlib import asynccontextmanager

from fastapi import FastAPI

from webhook_inbox.db import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(lifespan=lifespan)


@app.post("/inboxes")
async def inbox():
    alphabet = string.ascii_letters + string.digits
    request_id = "".join(secrets.choice(alphabet) for i in range(8))
    return request_id

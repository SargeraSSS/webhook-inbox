import asyncio
from collections.abc import AsyncIterable
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from webhook_inbox.config import settings
from webhook_inbox.db import Base, Inbox, WebhookRequest, engine, get_session

SessionDep = Annotated[AsyncSession, Depends(get_session)]
METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]
HEADERS_TO_MASK = {"authorization", "cookie"}
subscribers = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(lifespan=lifespan)


def mask_headers(headers: dict[str, str]) -> dict[str, str]:
    result = {}
    for name, value in headers.items():
        if name.lower() in HEADERS_TO_MASK:
            result[name] = "***"
        else:
            result[name] = value
    return result


async def get_inbox_or_404(inbox_id: str, session: SessionDep) -> Inbox:
    inbox = await session.get(Inbox, inbox_id)
    if inbox is None:
        raise HTTPException(status_code=404, detail="Inbox does not exist")
    return inbox


InboxDep = Annotated[Inbox, Depends(get_inbox_or_404)]


def to_event(webhook: WebhookRequest) -> ServerSentEvent:
    return ServerSentEvent(
        data={
            "method": webhook.method,
            "headers": mask_headers(webhook.headers),
            "path": webhook.path,
        },
        id=str(webhook.id),
    )


async def read_body_limited(request: Request, limit: int) -> bytes:
    content_length = request.headers.get("content-length")
    if (
        content_length is not None
        and content_length.isdigit()
        and int(content_length) > limit
    ):
        raise HTTPException(status_code=413)

    buffer = bytearray()
    async for chunk in request.stream():
        buffer += chunk
        if len(buffer) > limit:
            raise HTTPException(status_code=413)
    return bytes(buffer)


@app.post("/inboxes", status_code=201)
async def inbox(session: SessionDep):
    new_inbox = Inbox()
    session.add(new_inbox)
    await session.commit()
    return {"id": new_inbox.id, "url": f"/hook/{new_inbox.id}"}


@app.api_route(path="/hook/{inbox_id}/{full_path:path}", methods=METHODS)
async def catch_all(
    inbox: InboxDep, request: Request, full_path: str, session: SessionDep
):
    body = await read_body_limited(request, settings.max_body_size)

    web_request = WebhookRequest(
        inbox_id=inbox.id,
        method=request.method,
        path=full_path,
        query=dict(request.query_params),
        headers=dict(request.headers),
        body=body,
        ip=request.client.host if request.client is not None else None,
    )
    session.add(web_request)
    await session.flush()
    keep_ids = (
        select(WebhookRequest.id)
        .where(WebhookRequest.inbox_id == inbox.id)
        .order_by(WebhookRequest.id.desc())
        .limit(settings.max_requests)
    )
    await session.execute(
        delete(WebhookRequest).where(
            WebhookRequest.inbox_id == inbox.id,
            WebhookRequest.id.not_in(keep_ids),
        )
    )
    await session.commit()
    for q in subscribers.get(inbox.id, set()):
        q.put_nowait(web_request)
    return {"ok": True}


@app.get("/inboxes/{inbox_id}/stream", response_class=EventSourceResponse)
async def sse_inboxes(
    inbox: InboxDep,
    session: SessionDep,
    last_event_id: Annotated[str | None, Header()] = None,
) -> AsyncIterable[ServerSentEvent]:
    q = asyncio.Queue()
    subscribers.setdefault(inbox.id, set()).add(q)
    try:
        if last_event_id is not None and last_event_id.isdigit():
            missed_query = (
                select(WebhookRequest)
                .where(
                    WebhookRequest.inbox_id == inbox.id,
                    WebhookRequest.id > int(last_event_id),
                )
                .order_by(WebhookRequest.id)
            )
            for missed in await session.scalars(missed_query):
                yield to_event(missed)
        while True:
            webhook = await q.get()
            yield to_event(webhook)
    finally:
        subscribers[inbox.id].discard(q)
        if not subscribers[inbox.id]:
            subscribers.pop(inbox.id, None)

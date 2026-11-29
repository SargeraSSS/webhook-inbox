import secrets
import string
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, LargeBinary, String, func
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

DATABASE_URL = "sqlite+aiosqlite:///./inbox.db"

engine = create_async_engine(DATABASE_URL)

SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


def generate_id(length: int = 8) -> str:
    alphabet = string.ascii_letters + string.digits
    generated_id = "".join(secrets.choice(alphabet) for _ in range(length))
    return generated_id


class Base(DeclarativeBase):
    pass


class Inbox(Base):
    __tablename__ = "inboxes"
    id: Mapped[str] = mapped_column(String(8), primary_key=True, default=generate_id)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class WebhookRequest(Base):
    __tablename__ = "requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    inbox_id: Mapped[str] = mapped_column(ForeignKey("inboxes.id"), index=True)
    method: Mapped[str] = mapped_column(String(10))
    path: Mapped[str]
    query: Mapped[dict] = mapped_column(JSON)
    headers: Mapped[dict] = mapped_column(JSON)
    body: Mapped[bytes] = mapped_column(LargeBinary, nullable=True)
    ip: Mapped[str | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


async def get_session():
    async with SessionLocal() as session:
        yield session

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text as sql_text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.config import settings
from app.db import Base


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=sql_text("gen_random_uuid()")
    )


def _fk(target: str, *, nullable: bool = False, ondelete: str = "CASCADE") -> Mapped[Any]:
    return mapped_column(
        UUID(as_uuid=True), ForeignKey(target, ondelete=ondelete), nullable=nullable, index=True
    )


def _now() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=sql_text("now()"), index=True)


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    nickname: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, server_default="member")
    failed_logins: Mapped[int] = mapped_column(Integer, server_default="0")
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = _now()


class Book(Base):
    """작품이 실린 책. 작품은 책 안의 순서로 묶인다."""

    __tablename__ = "books"

    id: Mapped[uuid.UUID] = _uuid_pk()
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    publisher: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, index=True)
    publication_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class Work(Base):
    """초단편 한 편."""

    __tablename__ = "works"
    __table_args__ = (UniqueConstraint("book_id", "order_in_book", name="uq_works_book_order"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    book_id: Mapped[uuid.UUID] = _fk("books.id")
    order_in_book: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    author: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    one_line_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # 전문가가 미리 읽고 매긴 점수(10점제). 일부 작품에만 있다.
    editorial_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(3, 1), nullable=True)
    # 이용 허락을 받은 작품인가. reading_mode="licensed"에서 본문 제공 여부를 정한다.
    licensed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("false"))
    body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    length_chars: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    first_published: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    embedding: Mapped[Optional[Any]] = mapped_column(Vector(settings.embed_dim), nullable=True)
    created_at: Mapped[datetime] = _now()


class Read(Base):
    """별점과 한 줄 평. 사용자·작품마다 한 행."""

    __tablename__ = "reads"
    __table_args__ = (UniqueConstraint("user_id", "work_id", name="uq_reads_user_work"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    work_id: Mapped[uuid.UUID] = _fk("works.id")
    rating: Mapped[Optional[Decimal]] = mapped_column(Numeric(2, 1), nullable=True)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    read_at: Mapped[datetime] = _now()


class Event(Base):
    """행동 기록 — 완독(finish)·구매 링크 클릭(purchase_click)·읽기 신호(heartbeat).

    연속 읽기, 달력, 정산이 모두 이 표에서 나온다.
    """

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    work_id: Mapped[Optional[uuid.UUID]] = _fk("works.id", nullable=True)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    source: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    meta: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = _now()


class Setting(Base):
    """운영 중에 바꾸는 값 — reading_mode, partner_publishers."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=sql_text("now()"), onupdate=sql_text("now()")
    )


class AuditLog(Base):
    """누가 언제 무엇을 했는지 남기는 기록."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    actor_user_id: Mapped[Optional[uuid.UUID]] = _fk("users.id", nullable=True, ondelete="SET NULL")
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    target: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    meta: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    ts: Mapped[datetime] = _now()

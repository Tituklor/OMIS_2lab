"""Классы данных («data»): ORM-модели SQLAlchemy."""
from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

ROLE_CLIENT = "client"
ROLE_MODERATOR = "moderator"

# Статусы отзыва (написание — как в макетах интерфейса)
STATUS_DRAFT = "Черновик"
STATUS_ON_MODERATION = "На модерации"
STATUS_PUBLISHED = "Опубликован"
STATUS_REJECTED = "Отклонен"
STATUS_ARCHIVED = "Архивирован"

DECISION_APPROVED = "Одобрено"
DECISION_REJECTED = "Отклонено"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    passwordHash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default=ROLE_CLIENT)


class ObjectOfReview(Base):
    __tablename__ = "objects"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[Optional[str]] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(100))


class Moderation(Base):
    __tablename__ = "moderations"

    id: Mapped[int] = mapped_column(primary_key=True)
    decision: Mapped[str] = mapped_column(String(30))
    reason: Mapped[Optional[str]] = mapped_column(Text)
    date: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    moderatorId: Mapped[int] = mapped_column(ForeignKey("users.id"))
    reviewId: Mapped[int] = mapped_column(ForeignKey("reviews.id"))


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="ck_review_rating"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    rating: Mapped[int] = mapped_column(Integer)  # {1..5}
    status: Mapped[str] = mapped_column(String(30), default=STATUS_DRAFT)
    date: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    userId: Mapped[int] = mapped_column(ForeignKey("users.id"))
    objectId: Mapped[int] = mapped_column(ForeignKey("objects.id"))
    moderation: Mapped[Optional["Moderation"]] = relationship(
        uselist=False, lazy="joined", cascade="all, delete-orphan")


class Analytics(Base):
    __tablename__ = "analytics"

    id: Mapped[int] = mapped_column(primary_key=True)
    avgRating: Mapped[float] = mapped_column(Float)
    reviewCount: Mapped[int] = mapped_column(Integer)
    date: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    objectId: Mapped[int] = mapped_column(ForeignKey("objects.id"))

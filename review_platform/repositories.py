"""Репозитории: InMemoryReviewRepository, DatabaseReviewRepository (SQLAlchemy)
и вспомогательный ObjectOfReviewRepository."""
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from .interfaces import IReviewRepository
from .models import ObjectOfReview, Review


class InMemoryReviewRepository(IReviewRepository):
    """Отзывы хранятся в оперативной памяти."""

    def __init__(self) -> None:
        self._items: dict[int, Review] = {}
        self._nextId = 1

    def save(self, review: Review) -> Review:
        if not review.id:
            review.id = self._nextId
            self._nextId += 1
        self._items[review.id] = review
        return review

    def findById(self, id: int) -> Optional[Review]:
        return self._items.get(id)

    def findByUser(self, userId: int) -> list[Review]:
        return sorted((r for r in self._items.values() if r.userId == userId),
                      key=lambda r: r.date, reverse=True)

    def findByObject(self, objectId: int) -> list[Review]:
        return [r for r in self._items.values() if r.objectId == objectId]

    def findByStatus(self, status: str) -> list[Review]:
        return sorted((r for r in self._items.values() if r.status == status),
                      key=lambda r: r.date)


class DatabaseReviewRepository(IReviewRepository):
    """Отзывы хранятся в БД (SQLAlchemy ORM)."""

    def __init__(self, sessionFactory: sessionmaker) -> None:
        self._sessionFactory = sessionFactory

    def save(self, review: Review) -> Review:
        with self._sessionFactory() as session:
            session.add(review)
            session.commit()
            session.refresh(review)  # подгружает id и связанную модерацию
        return review

    def findById(self, id: int) -> Optional[Review]:
        with self._sessionFactory() as session:
            return session.get(Review, id)

    def _select(self, *criteria, newestFirst: bool = False) -> list[Review]:
        order = Review.date.desc() if newestFirst else Review.date
        with self._sessionFactory() as session:
            stmt = select(Review).where(*criteria).order_by(order)
            return list(session.scalars(stmt).unique().all())

    def findByUser(self, userId: int) -> list[Review]:
        return self._select(Review.userId == userId, newestFirst=True)

    def findByObject(self, objectId: int) -> list[Review]:
        return self._select(Review.objectId == objectId)

    def findByStatus(self, status: str) -> list[Review]:
        return self._select(Review.status == status)


class ObjectOfReviewRepository:
    """Объекты оценки (товары и услуги)."""

    def __init__(self, sessionFactory: sessionmaker) -> None:
        self._sessionFactory = sessionFactory

    def save(self, obj: ObjectOfReview) -> ObjectOfReview:
        with self._sessionFactory() as session:
            session.add(obj)
            session.commit()
        return obj

    def findById(self, id: int) -> Optional[ObjectOfReview]:
        with self._sessionFactory() as session:
            return session.get(ObjectOfReview, id)

    def findAll(self) -> list[ObjectOfReview]:
        with self._sessionFactory() as session:
            return list(session.scalars(select(ObjectOfReview).order_by(ObjectOfReview.id)).all())

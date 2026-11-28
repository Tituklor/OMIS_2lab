"""Сервисы: AuthService, ReviewService, ModerationService, AnalyticsService, NotificationService."""
import hashlib
import hmac
import logging
import re
import secrets
from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from .interfaces import (IAuthService, INotificationService, IReviewApprovedListener,
                         IReviewRepository)
from .models import (DECISION_APPROVED, DECISION_REJECTED, ROLE_CLIENT, STATUS_ON_MODERATION,
                     STATUS_PUBLISHED, STATUS_REJECTED, Analytics, Moderation, Review, User)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
logger = logging.getLogger("review_platform.notifications")


class AuthService(IAuthService):
    """Регистрация, вход и смена пароля; пользователи хранятся в БД (SQLAlchemy)."""

    def __init__(self, sessionFactory: sessionmaker) -> None:
        self._sessionFactory = sessionFactory

    @staticmethod
    def hashPassword(password: str, salt: Optional[str] = None) -> str:
        salt = salt or secrets.token_hex(8)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode(), 100_000)
        return f"{salt}${digest.hex()}"

    @staticmethod
    def verifyPassword(password: str, stored: str) -> bool:
        salt = stored.partition("$")[0]
        return hmac.compare_digest(AuthService.hashPassword(password, salt), stored)

    def login(self, email: str, password: str) -> Optional[User]:
        user = self.findByEmail(email)
        if user is not None and self.verifyPassword(password, user.passwordHash):
            return user
        return None

    def register(self, name: str, email: str, password: str) -> bool: # Регестрация
        return self.createUser(name, email, password, ROLE_CLIENT) is not None

    def createUser(self, name: str, email: str, password: str,
                   role: str = ROLE_CLIENT) -> Optional[User]:
        email = email.strip().lower()
        if not name.strip() or not password or not EMAIL_RE.match(email):
            return None
        if self.findByEmail(email) is not None:  # email уже занят
            return None
        user = User(name=name.strip(), email=email, passwordHash=self.hashPassword(password),
                    role=role)
        with self._sessionFactory() as session:
            session.add(user)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                return None
        return user

    def findByEmail(self, email: str) -> Optional[User]:
        with self._sessionFactory() as session:
            return session.scalar(select(User).where(User.email == email.strip().lower()))

    def getUser(self, userId: int) -> Optional[User]:
        with self._sessionFactory() as session:
            return session.get(User, userId)

    def changePassword(self, userId: int, newPassword: str) -> bool:
        if not newPassword:
            return False
        with self._sessionFactory() as session:
            user = session.get(User, userId)
            if user is None:
                return False
            user.passwordHash = self.hashPassword(newPassword)
            session.commit()
        return True


class NotificationService(INotificationService, IReviewApprovedListener):
    """Уведомления (имитация: пишутся в журнал и накапливаются в памяти)."""

    def __init__(self) -> None:
        self.sent: list[tuple[int, str]] = []

    def sendNotification(self, userId: int, message: str) -> None:
        self.sent.append((userId, message))
        logger.info("Уведомление пользователю #%s: %s", userId, message)

    def notifyModerators(self, review: Review) -> None:
        logger.info("Модераторам: отзыв #%s ожидает проверки", review.id)

    def onReviewApproved(self, review: Review) -> None:
        self.sendNotification(review.userId, "Ваш отзыв опубликован")


class ReviewService:
    def __init__(self, repository: IReviewRepository, notifications: INotificationService) -> None:
        self.repository = repository
        self.notifications = notifications

    def submitReview(self, review: Review) -> bool:
        if not 1 <= review.rating <= 5 or not review.text.strip():
            return False
        review.status = STATUS_ON_MODERATION
        review.date = datetime.now()
        self.repository.save(review)
        self.notifications.notifyModerators(review)
        self.notifications.sendNotification(review.userId, "Ваш отзыв отправлен на модерацию")
        return True

    def getReviewsByUser(self, userId: int) -> list[Review]:
        return self.repository.findByUser(userId)

    def getPendingReviews(self) -> list[Review]:
        return self.repository.findByStatus(STATUS_ON_MODERATION)

    def getReview(self, reviewId: int) -> Optional[Review]:
        return self.repository.findById(reviewId)


class AnalyticsService:
    def __init__(self, repository: IReviewRepository) -> None:
        self.repository = repository
        self._data: dict[int, Analytics] = {}

    def updateRating(self, objectId: int) -> None:
        published = [r for r in self.repository.findByObject(objectId)
                     if r.status == STATUS_PUBLISHED]
        if not published:
            self._data.pop(objectId, None)
            return
        avg = round(sum(r.rating for r in published) / len(published), 2)
        self._data[objectId] = Analytics(id=objectId, avgRating=avg, reviewCount=len(published),
                                         date=datetime.now(), objectId=objectId)

    def getDashboardData(self) -> list[Analytics]:
        return sorted(self._data.values(), key=lambda a: a.objectId)

    def getOverallStats(self) -> dict:
        """Общая статистика для главной страницы и отчёта.
        Положительные — оценки 4–5, нейтральные — 3, отрицательные — 1–2."""
        published = self.repository.findByStatus(STATUS_PUBLISHED)
        pending = self.repository.findByStatus(STATUS_ON_MODERATION)
        total = len(published)
        return {
            "total": total,
            "avgRating": sum(r.rating for r in published) / total if total else 0.0,
            "pending": len(pending),
            "positive": sum(1 for r in published if r.rating >= 4),
            "neutral": sum(1 for r in published if r.rating == 3),
            "negative": sum(1 for r in published if r.rating <= 2),
        }


class ModerationService:
    def __init__(self, repository: IReviewRepository, notifications: INotificationService,
                 analytics: AnalyticsService) -> None:
        self.repository = repository
        self.notifications = notifications
        self.analytics = analytics
        self._listeners: list[IReviewApprovedListener] = []

    def addListener(self, listener: IReviewApprovedListener) -> None:
        self._listeners.append(listener)

    def _pending(self, reviewId: int) -> Optional[Review]:
        review = self.repository.findById(reviewId)
        return review if review is not None and review.status == STATUS_ON_MODERATION else None

    def approveReview(self, reviewId: int, moderatorId: int) -> bool:
        review = self._pending(reviewId)
        if review is None:
            return False
        review.moderation = Moderation(decision=DECISION_APPROVED, reason=None,
                                       date=datetime.now(), moderatorId=moderatorId)
        review.status = STATUS_PUBLISHED
        self.repository.save(review)
        self.analytics.updateRating(review.objectId)
        for listener in self._listeners:
            listener.onReviewApproved(review)
        return True

    def rejectReview(self, reviewId: int, moderatorId: int, reason: str) -> bool:
        review = self._pending(reviewId)
        if review is None or not reason.strip():
            return False
        review.moderation = Moderation(decision=DECISION_REJECTED, reason=reason.strip(),
                                       date=datetime.now(), moderatorId=moderatorId)
        review.status = STATUS_REJECTED
        self.repository.save(review)
        self.notifications.sendNotification(
            review.userId, f"Ваш отзыв отклонён. Причина: {reason.strip()}")
        return True

"""Класс Application («main, injector»): создаёт сервисы и запускает интерфейс."""
import os
from datetime import datetime, timedelta
from typing import Optional

from .controllers import ReviewController
from .database import createSessionFactory
from .models import (DECISION_APPROVED, DECISION_REJECTED, ROLE_CLIENT, ROLE_MODERATOR,
                     STATUS_ON_MODERATION, STATUS_PUBLISHED, STATUS_REJECTED, Moderation,
                     ObjectOfReview, Review)
from .repositories import (DatabaseReviewRepository, InMemoryReviewRepository,
                           ObjectOfReviewRepository)
from .services import (AnalyticsService, AuthService, ModerationService, NotificationService,
                       ReviewService)
from .ui import MainUI


class Application:
    def __init__(self, databaseUrl: Optional[str] = None, repositoryKind: Optional[str] = None,
                 seedDemoData: bool = True) -> None:
        self.databaseUrl = databaseUrl or os.environ.get("REVIEWS_DATABASE_URL", "sqlite:///db.sqlite3")
        self.repositoryKind = repositoryKind or os.environ.get("REVIEWS_REPOSITORY", "database")
        self.seedDemoData = seedDemoData
        self.ui: Optional[MainUI] = None

    def main(self, args: Optional[list[str]] = None) -> None:
        if args and "--memory" in args:
            self.repositoryKind = "memory"
        self.initializeServices()
        self.startUI()

    def initializeServices(self) -> None:
        """Внедрение зависимостей через конструкторы (ручной injector)."""
        sessionFactory = createSessionFactory(self.databaseUrl)
        if self.repositoryKind == "memory":
            self.reviewRepository = InMemoryReviewRepository()
        else:
            self.reviewRepository = DatabaseReviewRepository(sessionFactory)
        self.objectRepository = ObjectOfReviewRepository(sessionFactory)
        self.authService = AuthService(sessionFactory)
        self.notificationService = NotificationService()
        self.reviewService = ReviewService(self.reviewRepository, self.notificationService)
        self.analyticsService = AnalyticsService(self.reviewRepository)
        self.moderationService = ModerationService(
            self.reviewRepository, self.notificationService, self.analyticsService)
        self.moderationService.addListener(self.notificationService)
        self.reviewController = ReviewController(self.reviewService)
        if self.seedDemoData:
            self._seedDemoData()
        for obj in self.objectRepository.findAll():
            self.analyticsService.updateRating(obj.id)

    def startUI(self) -> None:
        self.ui = MainUI(self.authService, self.reviewController, self.reviewService,
                         self.moderationService, self.analyticsService, self.objectRepository)

    # ------------------------------------------------------------------ демо-данные
    def _seedDemoData(self) -> None:
        """Данные, соответствующие макетам: Иван, модератор, «Ресторан «Уют»», «Кафе «Кофеин»»."""
        auth = self.authService
        ivan = auth.findByEmail("ivan@example.com") or auth.createUser(
            "Иван", "ivan@example.com", "123456", ROLE_CLIENT)
        anna = auth.findByEmail("anna@example.com") or auth.createUser(
            "Анна", "anna@example.com", "123456", ROLE_CLIENT)
        moder = auth.findByEmail("moderator@example.com") or auth.createUser(
            "Модератор", "moderator@example.com", "moderator", ROLE_MODERATOR)
        objects = self.objectRepository.findAll()
        if not objects:
            objects = [self.objectRepository.save(ObjectOfReview(name=n, category=c)) for n, c in (
                ("Ресторан «Уют»", "Ресторан"), ("Кафе «Кофеин»", "Кафе"), ("Доставка", "Услуга"))]
        uyut, cafe, delivery = objects[0], objects[1], objects[2]
        if self.reviewRepository.findByObject(uyut.id):
            return  # отзывы уже есть

        now = datetime.now()

        def add(user, obj, rating, text, status, ago, reason=None):
            review = Review(text=text, rating=rating, status=status, userId=user.id,
                            objectId=obj.id, date=now - ago)
            if status != STATUS_ON_MODERATION:
                decision = DECISION_APPROVED if status == STATUS_PUBLISHED else DECISION_REJECTED
                review.moderation = Moderation(decision=decision, reason=reason, date=now - ago,
                                               moderatorId=moder.id)
            self.reviewRepository.save(review)

        for i, rating in enumerate((5, 5, 5, 5, 4)):
            add(anna, uyut, rating, "Отличное место.", STATUS_PUBLISHED, timedelta(days=10 + i))
        add(ivan, cafe, 5, "Отличный кофе.", STATUS_PUBLISHED, timedelta(days=1))
        add(anna, cafe, 4, "Уютно и вкусно.", STATUS_PUBLISHED, timedelta(days=4))
        add(ivan, delivery, 2, "Заказ доставили с опозданием.", STATUS_REJECTED, timedelta(days=2),
            "в тексте указаны персональные данные.")
        add(ivan, uyut, 4, "Хорошее обслуживание, приятная атмосфера.", STATUS_ON_MODERATION,
            timedelta(hours=3))
        add(anna, cafe, 2, "Долго ждали заказ", STATUS_ON_MODERATION, timedelta(hours=2))


_application: Optional[Application] = None


def get_application() -> Application:
    """Единственный экземпляр приложения для Django-представлений."""
    global _application
    if _application is None:
        _application = Application()
        _application.main()
    return _application


def set_application(app: Optional[Application]) -> None:
    global _application
    _application = app

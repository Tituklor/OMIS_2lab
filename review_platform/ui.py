"""Граничный класс MainUI («boundary»): формирует экраны Э1–Э16 (макеты интерфейса, рис. 11–14
и диаграмма состояний UI, рис. 15). Каждый метод showXxx возвращает HTML-страницу."""
from typing import Optional

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from .controllers import ReviewController
from .models import ROLE_MODERATOR, Review, User
from .repositories import ObjectOfReviewRepository
from .services import AnalyticsService, AuthService, ModerationService, ReviewService

T = "web/"  # каталог шаблонов


def _num(value: float) -> str:
    """4.8 -> «4,8» (как в макетах)."""
    return f"{value:.1f}".replace(".", ",")


def _short(text: str, limit: int = 40) -> str:
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


class MainUI:
    def __init__(self, authService: AuthService, reviewController: ReviewController,
                 reviewService: ReviewService, moderationService: ModerationService,
                 analyticsService: AnalyticsService,
                 objectRepository: ObjectOfReviewRepository) -> None:
        self.auth = authService
        self.reviewController = reviewController
        self.reviewService = reviewService
        self.moderationService = moderationService
        self.analyticsService = analyticsService
        self.objects = objectRepository

    # ------------------------------------------------------------ вспомогательное
    def currentUser(self, request: HttpRequest) -> Optional[User]:
        userId = request.session.get("userId")
        return self.auth.getUser(userId) if userId else None

    def _objectName(self, objectId: int) -> str:
        obj = self.objects.findById(objectId)
        return obj.name if obj else f"Объект №{objectId}"

    def _ctx(self, request: HttpRequest, title: str, nav: bool = True, **extra) -> dict:
        ctx = {"title": title, "roleLabel": None, "isModerator": False}
        user = self.currentUser(request) if nav else None
        if user is not None:
            ctx["isModerator"] = user.role == ROLE_MODERATOR
            ctx["roleLabel"] = "Модератор" if ctx["isModerator"] else "Клиент"
        ctx.update(extra)
        return ctx

    def _stats(self) -> dict:
        s = self.analyticsService.getOverallStats()
        return {"total": s["total"], "avg": _num(s["avgRating"]), "pending": s["pending"],
                "positive": s["positive"], "neutral": s["neutral"], "negative": s["negative"]}

    def _objectRatings(self) -> list[dict]:
        data = sorted(self.analyticsService.getDashboardData(),
                      key=lambda a: (-a.avgRating, a.objectId))
        return [{"name": self._objectName(a.objectId), "rating": _num(a.avgRating),
                 "barWidth": int(round(a.avgRating / 5 * 150))} for a in data]

    # ------------------------------------------------------------ Э1–Э6 (без меню)
    def showLoginForm(self, request: HttpRequest, error: bool = False, email: str = "") -> HttpResponse:
        """Э1. Вход в систему."""
        return render(request, T + "login.html",
                      self._ctx(request, "Вход в систему", nav=False, error=error, email=email))

    def showRegistration(self, request: HttpRequest, error: str = "",
                         form: Optional[dict] = None) -> HttpResponse:
        """Э2. Регистрация."""
        return render(request, T + "register.html", self._ctx(
            request, "Регистрация", nav=False, error=error, form=form or {}))

    def showPasswordRecovery(self, request: HttpRequest, error: str = "",
                             email: str = "") -> HttpResponse:
        """Э3. Восстановление пароля."""
        return render(request, T + "recovery.html", self._ctx(
            request, "Восстановление пароля", nav=False, error=error, email=email))

    def showLetterSent(self, request: HttpRequest) -> HttpResponse:
        """Э4. Письмо отправлено."""
        return render(request, T + "letter_sent.html",
                      self._ctx(request, "Письмо отправлено", nav=False))

    def showNewPassword(self, request: HttpRequest, tokenValid: bool = True,
                        error: str = "") -> HttpResponse:
        """Э5. Новый пароль."""
        return render(request, T + "new_password.html", self._ctx(
            request, "Новый пароль", nav=False, tokenValid=tokenValid, error=error))

    def showPasswordChanged(self, request: HttpRequest) -> HttpResponse:
        """Э6. Пароль изменён."""
        return render(request, T + "password_changed.html",
                      self._ctx(request, "Пароль изменен", nav=False))

    # ------------------------------------------------------------ Э7–Э12 (клиент)
    def showMainPage(self, request: HttpRequest) -> HttpResponse:
        """Э7. Главная страница."""
        return render(request, T + "main.html", self._ctx(
            request, "Главная страница", stats=self._stats(), ratings=self._objectRatings()))

    def showDashboard(self, request: HttpRequest) -> HttpResponse:
        """Э8. Отчёт по отзывам."""
        return render(request, T + "report.html", self._ctx(
            request, "Отчет по отзывам", stats=self._stats(), ratings=self._objectRatings()))

    def showReviewForm(self, request: HttpRequest, error: str = "",
                       form: Optional[dict] = None) -> HttpResponse:
        """Э9. Форма отзыва."""
        form = form or {}
        objects = self.objects.findAll()
        chosen = form.get("objectId") or (str(objects[0].id) if objects else "")
        options = [{"id": o.id, "name": o.name, "selected": str(o.id) == chosen} for o in objects]
        return render(request, T + "review_form.html", self._ctx(
            request, "Форма отзыва", error=error, options=options,
            rating=form.get("rating", ""), text=form.get("text", "")))

    def showReviewSent(self, request: HttpRequest, review: Review) -> HttpResponse:
        """Э10. Отзыв отправлен."""
        return render(request, T + "review_sent.html", self._ctx(
            request, "Отзыв отправлен", review=review,
            objectName=self._objectName(review.objectId)))

    def showMyReviews(self, request: HttpRequest, error: str = "") -> HttpResponse:
        """Э11. Мои отзывы."""
        user = self.currentUser(request)
        rows = [{"id": r.id, "objectName": self._objectName(r.objectId), "rating": r.rating,
                 "status": r.status} for r in self.reviewService.getReviewsByUser(user.id)]
        return render(request, T + "my_reviews.html", self._ctx(
            request, "Мои отзывы", rows=rows, error=error))

    def showMyReviewCard(self, request: HttpRequest, review: Review) -> HttpResponse:
        """Э12. Карточка моего отзыва."""
        reason = review.moderation.reason if review.moderation else ""
        return render(request, T + "review_card.html", self._ctx(
            request, "Карточка моего отзыва", review=review, reason=reason,
            objectName=self._objectName(review.objectId)))

    # ------------------------------------------------------------ Э13–Э16 (модератор)
    def showModerationPanel(self, request: HttpRequest, error: str = "") -> HttpResponse:
        """Э13. Панель модератора."""
        pending = self.reviewService.getPendingReviews()
        rows = [{"id": r.id, "number": i, "objectName": self._objectName(r.objectId),
                 "rating": r.rating, "text": _short(r.text)} for i, r in enumerate(pending, 1)]
        return render(request, T + "moderation.html", self._ctx(
            request, "Панель модератора", rows=rows, count=len(rows), error=error))

    def showReviewCheck(self, request: HttpRequest, review: Review, error: str = "",
                        reason: str = "") -> HttpResponse:
        """Э14. Проверка отзыва."""
        author = self.auth.getUser(review.userId)
        return render(request, T + "review_check.html", self._ctx(
            request, "Проверка отзыва", review=review, error=error, reason=reason,
            objectName=self._objectName(review.objectId),
            authorName=author.name if author else "—"))

    def showReviewPublished(self, request: HttpRequest) -> HttpResponse:
        """Э15. Отзыв опубликован."""
        return render(request, T + "review_published.html",
                      self._ctx(request, "Отзыв опубликован"))

    def showReviewRejected(self, request: HttpRequest, review: Review) -> HttpResponse:
        """Э16. Отзыв отклонён."""
        reason = review.moderation.reason if review.moderation else ""
        return render(request, T + "review_rejected.html",
                      self._ctx(request, "Отзыв отклонен", reason=reason))

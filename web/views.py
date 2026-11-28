"""Представления Django: принимают ввод пользователя, вызывают контроллер/сервисы
и отдают экраны через MainUI. Переходы соответствуют диаграмме состояний UI (рис. 15)."""
from functools import wraps

from django.core import signing
from django.core.mail import send_mail
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from review_platform.application import get_application
from review_platform.models import ROLE_MODERATOR, STATUS_ON_MODERATION, STATUS_REJECTED
from review_platform.services import EMAIL_RE

RESET_SALT = "password-reset"
RESET_MAX_AGE = 3600  # ссылка действует 1 час


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def login_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        user = get_application().ui.currentUser(request)
        if user is None:
            return redirect("login")
        request.reviewUser = user
        return view(request, *args, **kwargs)
    return wrapper


def moderator_required(view):
    """«Панель модератора» доступна только модератору."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if request.reviewUser.role != ROLE_MODERATOR:
            return redirect("main")
        return view(request, *args, **kwargs)
    return login_required(wrapper)


# ---------------------------------------------------------------- Э1–Э6
@require_http_methods(["GET", "POST"])
def login_view(request):
    app = get_application()
    if request.method == "POST":
        email = request.POST.get("email", "")
        user = app.authService.login(email, request.POST.get("password", ""))
        if user is None:  # ошибка ввода — остаёмся на экране
            return app.ui.showLoginForm(request, error=True, email=email)
        request.session["userId"] = user.id
        return redirect("moderation" if user.role == ROLE_MODERATOR else "main")
    return app.ui.showLoginForm(request)


@require_http_methods(["GET", "POST"])
def register_view(request):# Регестрация
    app = get_application()
    if request.method == "POST":
        form = {k: request.POST.get(k, "").strip() for k in ("name", "email")}
        password, password2 = request.POST.get("password", ""), request.POST.get("password2", "")
        if not (form["name"] and form["email"] and password and password2):
            error = "Заполните все поля."
        elif not EMAIL_RE.match(form["email"]):
            error = "Введите корректный адрес электронной почты."
        elif password != password2:
            error = "Пароли не совпадают."
        elif not app.authService.register(form["name"], form["email"], password):
            error = "Пользователь с таким email уже существует."
        else:
            user = app.authService.login(form["email"], password)
            request.session["userId"] = user.id
            return redirect("main")
        return app.ui.showRegistration(request, error=error, form=form)
    return app.ui.showRegistration(request)


@require_http_methods(["GET", "POST"])
def password_recovery_view(request):
    app = get_application()
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        if not EMAIL_RE.match(email):
            return app.ui.showPasswordRecovery(
                request, error="Введите корректный адрес электронной почты.", email=email)
        user = app.authService.findByEmail(email)
        if user is not None:
            token = signing.dumps({"u": user.id, "h": user.passwordHash[-12:]}, salt=RESET_SALT)
            link = request.build_absolute_uri(reverse("password_new", args=[token]))
            send_mail("Восстановление пароля",
                      f"Для смены пароля перейдите по ссылке: {link}\n",
                      "no-reply@reviews.local", [user.email])
        return redirect("password_sent")  # не раскрываем, существует ли учётная запись
    return app.ui.showPasswordRecovery(request)


def password_sent_view(request):
    return get_application().ui.showLetterSent(request)


def _userFromToken(token):
    try:
        data = signing.loads(token, salt=RESET_SALT, max_age=RESET_MAX_AGE)
    except signing.BadSignature:
        return None
    user = get_application().authService.getUser(data.get("u"))
    if user is None or user.passwordHash[-12:] != data.get("h"):  # ссылка уже использована
        return None
    return user


@require_http_methods(["GET", "POST"])
def password_new_view(request, token):
    app = get_application()
    user = _userFromToken(token)
    if user is None:
        return app.ui.showNewPassword(request, tokenValid=False)
    if request.method == "POST":
        password, password2 = request.POST.get("password", ""), request.POST.get("password2", "")
        if not password or not password2:
            return app.ui.showNewPassword(request, error="Заполните оба поля.")
        if password != password2:
            return app.ui.showNewPassword(request, error="Пароли не совпадают.")
        app.authService.changePassword(user.id, password)
        return redirect("password_changed")
    return app.ui.showNewPassword(request)


def password_changed_view(request):
    return get_application().ui.showPasswordChanged(request)


@require_POST
def logout_view(request): # выход
    request.session.flush()
    return redirect("login")


# ---------------------------------------------------------------- Э7–Э12
@login_required
def main_view(request):
    return get_application().ui.showMainPage(request)


@login_required
def report_view(request):
    return get_application().ui.showDashboard(request)


@login_required
@require_http_methods(["GET", "POST"])
def review_new_view(request):
    app = get_application()
    if request.method == "POST":
        form = {k: request.POST.get(k, "") for k in ("objectId", "rating", "text")}
        objectId, rating = _int(form["objectId"]), _int(form["rating"])
        if objectId is None or app.objectRepository.findById(objectId) is None:
            error = "Выберите объект оценки."
        elif rating is None or not 1 <= rating <= 5:
            error = "Поставьте оценку от 1 до 5."
        elif not form["text"].strip():
            error = "Напишите текст отзыва."
        else:
            user = request.reviewUser
            if app.reviewController.submitReview(user.id, objectId, form["text"], rating):
                review = app.reviewService.getReviewsByUser(user.id)[0]
                return redirect("review_sent", review_id=review.id)
            error = "Не удалось отправить отзыв."
        return app.ui.showReviewForm(request, error=error, form=form)
    return app.ui.showReviewForm(request)


def _ownReview(request, review_id):
    review = get_application().reviewService.getReview(review_id)
    if review is None or review.userId != request.reviewUser.id:
        raise Http404("Отзыв не найден")
    return review


@login_required
def review_sent_view(request, review_id):
    return get_application().ui.showReviewSent(request, _ownReview(request, review_id))


@login_required
def my_reviews_view(request):
    return get_application().ui.showMyReviews(request)


@login_required
def my_review_open_view(request):
    reviewId = _int(request.GET.get("id"))
    if reviewId is None:
        return get_application().ui.showMyReviews(request, error="Выберите отзыв в списке.")
    return redirect("my_review_card", review_id=reviewId)


@login_required
def my_review_card_view(request, review_id):
    return get_application().ui.showMyReviewCard(request, _ownReview(request, review_id))


# ---------------------------------------------------------------- Э13–Э16
@moderator_required
def moderation_view(request):
    return get_application().ui.showModerationPanel(request)


@moderator_required
def moderation_open_view(request):
    reviewId = _int(request.GET.get("id"))
    if reviewId is None:
        return get_application().ui.showModerationPanel(request, error="Нет отзыва для проверки.")
    return redirect("moderation_check", review_id=reviewId)


@moderator_required
@require_http_methods(["GET", "POST"])
def moderation_check_view(request, review_id):
    app = get_application()
    review = app.reviewService.getReview(review_id)
    if review is None or review.status != STATUS_ON_MODERATION:
        return redirect("moderation")
    if request.method == "POST":
        action = request.POST.get("action")
        reason = request.POST.get("reason", "")
        moderatorId = request.reviewUser.id
        if action == "approve":
            if app.moderationService.approveReview(review.id, moderatorId):
                return redirect("moderation_published")
        elif action == "reject":
            if not reason.strip():  # ошибка ввода — остаёмся на экране
                return app.ui.showReviewCheck(
                    request, review, error="Укажите причину отклонения.", reason=reason)
            if app.moderationService.rejectReview(review.id, moderatorId, reason):
                return redirect("moderation_rejected", review_id=review.id)
        return app.ui.showReviewCheck(
            request, review, error="Не удалось выполнить действие.", reason=reason)
    return app.ui.showReviewCheck(request, review)


@moderator_required
def moderation_published_view(request):
    return get_application().ui.showReviewPublished(request)


@moderator_required
def moderation_rejected_view(request, review_id):
    review = get_application().reviewService.getReview(review_id)
    if review is None or review.status != STATUS_REJECTED:
        return redirect("moderation")
    return get_application().ui.showReviewRejected(request, review)

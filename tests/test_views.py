"""Проверка экранов Э1–Э16 и переходов между ними (макеты и диаграмма состояний UI)."""
import re

from django.core import mail
from django.test import Client, override_settings


def login(email="ivan@example.com", password="123456"):
    client = Client()
    response = client.post("/login/", {"email": email, "password": password})
    assert response.status_code == 302
    return client


def html(response):
    return response.content.decode()


def test_login_screen_matches_mockup(webApp):
    page = html(Client().get("/login/"))
    for text in ("Платформа учета и анализа клиентского опыта и отзывов", "Вход в систему",
                 "Email", "Пароль", "Войти", "Регистрация", "Забыли пароль?",
                 "При неверных данных: «Неверный email или пароль»."):
        assert text in page


def test_wrong_credentials_stay_on_login(webApp):
    response = Client().post("/login/", {"email": "ivan@example.com", "password": "bad"})
    assert response.status_code == 200
    assert 'class="hint error"' in html(response)


def test_anonymous_is_redirected_to_login(webApp):
    for url in ("/", "/report/", "/reviews/new/", "/reviews/my/", "/moderation/"):
        response = Client().get(url)
        assert response.status_code == 302 and response.url == "/login/"


def test_client_main_page_and_navigation(webApp):
    client = login()
    page = html(client.get("/"))
    for text in ("Главная страница", "Пользователь: Клиент", "Мои отзывы", "Оставить отзыв",
                 "Выход", "Общая статистика", "Всего отзывов: 7", "Средний рейтинг: 4,7",
                 "На модерации: 2", "Рейтинг объектов", "Ресторан «Уют»", "4,8",
                 "Кафе «Кофеин»", "4,5", "Построить отчет"):
        assert text in page, text
    assert 'href="/moderation/"' not in page  # «Панель модератора» — только модератору


def test_client_cannot_open_moderation_panel(webApp):
    response = login().get("/moderation/")
    assert response.status_code == 302 and response.url == "/"


def test_report_screen(webApp):
    page = html(login().get("/report/"))
    for text in ("Отчет по отзывам", "Период: Все время", "Объекты: Все", "Всего отзывов: 7",
                 "Средняя оценка: 4,7", "Положительных: 7", "Нейтральных: 0",
                 "Отрицательных: 0", "Назад"):
        assert text in page, text


def test_review_form_validation(webApp):
    client = login()
    page = html(client.get("/reviews/new/"))
    for text in ("Форма отзыва", "Объект оценки", "Оценка:", "Текст отзыва", "Отправить", "Отмена"):
        assert text in page
    response = client.post("/reviews/new/", {"objectId": "1", "rating": "", "text": "Текст"})
    assert response.status_code == 200 and "Поставьте оценку от 1 до 5." in html(response)
    response = client.post("/reviews/new/", {"objectId": "1", "rating": "4", "text": "  "})
    assert response.status_code == 200 and "Напишите текст отзыва." in html(response)


def test_full_review_scenario(webApp):
    client, moderator = login(), login("moderator@example.com", "moderator")

    # Э9 -> Э10: отзыв отправлен на модерацию
    response = client.post("/reviews/new/", {"objectId": "3", "rating": "5", "text": "Отлично!"})
    match = re.fullmatch(r"/reviews/sent/(\d+)/", response.url)
    assert match
    reviewId = match.group(1)
    page = html(client.get(response.url))
    for text in ("Отзыв отправлен", "Ваш отзыв отправлен на модерацию.", "Объект: Доставка",
                 "Оценка: 5 из 5", "Статус: На модерации"):
        assert text in page, text

    # Э11: «Мои отзывы» содержит новый отзыв со статусом «На модерации»
    page = html(client.get("/reviews/my/"))
    assert "Мои отзывы" in page and "На модерации" in page and "Отклонен" in page

    # Э13 -> Э14: модератор видит отзыв в очереди (было 2, стало 3)
    response = moderator.get("/moderation/")
    assert response.status_code == 200
    page = html(response)
    assert "Пользователь: Модератор" in page and "Отзывы на модерации: 3" in page
    page = html(moderator.get(f"/moderation/{reviewId}/"))
    assert "Проверка отзыва" in page and "Автор: Иван" in page and "Причина отклонения" in page

    # Э14 -> Э15: одобрение
    response = moderator.post(f"/moderation/{reviewId}/", {"action": "approve"})
    assert response.url == "/moderation/published/"
    page = html(moderator.get(response.url))
    assert "Рейтинг объекта и статистика обновлены." in page
    assert "Отзыв удален из очереди модерации." in page

    # главная страница клиента обновилась (7 -> 8 опубликованных, в очереди 2)
    page = html(client.get("/"))
    assert "Всего отзывов: 8" in page and "На модерации: 2" in page


def test_rejection_requires_reason(webApp):
    client, moderator = login(), login("moderator@example.com", "moderator")
    response = client.post("/reviews/new/", {"objectId": "2", "rating": "1", "text": "Плохо"})
    reviewId = re.search(r"/(\d+)/$", response.url).group(1)

    response = moderator.post(f"/moderation/{reviewId}/", {"action": "reject", "reason": " "})
    assert response.status_code == 200 and "Укажите причину отклонения." in html(response)

    response = moderator.post(f"/moderation/{reviewId}/",
                              {"action": "reject", "reason": "нецензурная лексика"})
    assert response.url == f"/moderation/rejected/{reviewId}/"
    page = html(moderator.get(response.url))
    assert "Причина: нецензурная лексика" in page
    assert "Автору отправлено уведомление с причиной отклонения." in page

    # Э12: клиент видит причину в карточке своего отзыва
    page = html(client.get(f"/reviews/my/{reviewId}/"))
    assert "Карточка моего отзыва" in page and "Статус: Отклонен" in page
    assert "Причина отклонения: нецензурная лексика" in page


def test_client_cannot_open_foreign_review_card(webApp):
    moderator = login("moderator@example.com", "moderator")
    assert moderator.get("/reviews/my/1/").status_code == 404


def test_registration(webApp):
    client = Client()
    response = client.post("/register/", {"name": "Пётр", "email": "petr@example.com",
                                          "password": "abc", "password2": "xyz"})
    assert "Пароли не совпадают." in html(response)
    response = client.post("/register/", {"name": "Пётр", "email": "ivan@example.com",
                                          "password": "abc", "password2": "abc"})
    assert "Пользователь с таким email уже существует." in html(response)
    response = client.post("/register/", {"name": "Пётр", "email": "petr@example.com",
                                          "password": "abc", "password2": "abc"})
    assert response.status_code == 302 and response.url == "/"
    assert "Пользователь: Клиент" in html(client.get("/"))


def test_logout_returns_to_login(webApp):
    client = login()
    response = client.post("/logout/")
    assert response.status_code == 302 and response.url == "/login/"
    assert client.get("/").url == "/login/"


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_password_recovery_flow(webApp):
    client = Client()
    # Э3 -> Э4
    response = client.post("/password/recovery/", {"email": "ivan@example.com"})
    assert response.url == "/password/sent/"
    page = html(client.get(response.url))
    assert "Письмо отправлено" in page and "Ко входу" in page
    assert len(mail.outbox) == 1
    link = re.search(r"http://testserver(/password/new/\S+/)", mail.outbox[0].body).group(1)

    # Э5 -> Э6
    page = html(client.get(link))
    assert "Новый пароль" in page and "Сохранить пароль" in page
    response = client.post(link, {"password": "newpass", "password2": "other"})
    assert "Пароли не совпадают." in html(response)
    response = client.post(link, {"password": "newpass", "password2": "newpass"})
    assert response.url == "/password/changed/"
    assert webApp.authService.login("ivan@example.com", "newpass") is not None
    assert webApp.authService.login("ivan@example.com", "123456") is None

    # ссылка одноразовая
    assert 'class="hint error"' in html(client.get(link))


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_recovery_does_not_reveal_unknown_email(webApp):
    response = Client().post("/password/recovery/", {"email": "nobody@example.com"})
    assert response.url == "/password/sent/"
    assert len(mail.outbox) == 0

import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

import pytest  # noqa: E402

from review_platform.application import Application, set_application  # noqa: E402
from review_platform.models import ROLE_MODERATOR, ObjectOfReview  # noqa: E402


@pytest.fixture(params=["memory", "database"])
def app(request):
    """Приложение без демо-данных; отзывы хранятся в памяти или в БД (SQLite в памяти)."""
    application = Application(databaseUrl="sqlite://", repositoryKind=request.param,
                              seedDemoData=False)
    application.main([])
    return application


@pytest.fixture
def world(app):
    """Клиент, модератор и два объекта оценки."""
    client = app.authService.createUser("Иван", "ivan@example.com", "123456")
    moder = app.authService.createUser("Модератор", "moderator@example.com", "moderator",
                                       ROLE_MODERATOR)
    cafe = app.objectRepository.save(ObjectOfReview(name="Кафе «Кофеин»", category="Кафе"))
    shop = app.objectRepository.save(ObjectOfReview(name="Ресторан «Уют»", category="Ресторан"))
    return {"app": app, "client": client, "moder": moder, "cafe": cafe, "shop": shop}


@pytest.fixture
def webApp():
    """Приложение с демо-данными для проверки веб-интерфейса (Django test client)."""
    application = Application(databaseUrl="sqlite://", repositoryKind="database",
                              seedDemoData=True)
    application.main([])
    set_application(application)
    yield application
    set_application(None)

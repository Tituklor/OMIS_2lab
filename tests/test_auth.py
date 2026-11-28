import pytest

from review_platform.application import Application


@pytest.fixture
def auth():
    application = Application(databaseUrl="sqlite://", seedDemoData=False)
    application.main([])
    return application.authService


def test_register_and_login(auth):
    assert auth.register("Иван", "Ivan@Example.com", "secret")
    user = auth.login("ivan@example.com", "secret")
    assert user is not None and user.name == "Иван" and user.role == "client"
    assert user.passwordHash != "secret"


def test_wrong_password_and_unknown_email(auth):
    auth.register("Иван", "ivan@example.com", "secret")
    assert auth.login("ivan@example.com", "wrong") is None
    assert auth.login("nobody@example.com", "secret") is None


def test_duplicate_or_invalid_registration_is_rejected(auth):
    assert auth.register("Иван", "ivan@example.com", "secret")
    assert not auth.register("Другой", "ivan@example.com", "secret")
    assert not auth.register("", "a@example.com", "secret")
    assert not auth.register("Имя", "not-an-email", "secret")
    assert not auth.register("Имя", "b@example.com", "")


def test_change_password(auth):
    auth.register("Иван", "ivan@example.com", "old")
    user = auth.findByEmail("ivan@example.com")
    assert auth.changePassword(user.id, "new")
    assert auth.login("ivan@example.com", "old") is None
    assert auth.login("ivan@example.com", "new") is not None

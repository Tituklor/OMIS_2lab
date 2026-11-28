# Платформа учета и анализа клиентского опыта и отзывов — ЛР №2

Реализация объектной модели из ЛР №1. Технологии (по рекомендациям отчёта):
**Django** — веб-интерфейс, **SQLAlchemy** — работа с БД (SQLite), **pytest** — тесты.

## Запуск
```
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver
```
Открыть http://127.0.0.1:8000/ . Демо-аккаунты: клиент `ivan@example.com` / `123456`,
модератор `moderator@example.com` / `moderator`. Письмо со ссылкой восстановления пароля выводится в консоль.

Режим хранения отзывов в памяти: `REVIEWS_REPOSITORY=memory python manage.py runserver`.

## Тесты
```
pytest
```

## Структура
| Путь | Содержимое |
|---|---|
| `review_platform/application.py` | `Application` («main, injector») |
| `review_platform/ui.py` | `MainUI` («boundary»): экраны Э1–Э16 |
| `review_platform/controllers.py` | `ReviewController` |
| `review_platform/services.py` | `AuthService`, `ReviewService`, `ModerationService`, `AnalyticsService`, `NotificationService` |
| `review_platform/interfaces.py` | `IAuthService`, `IReviewRepository`, `IReviewApprovedListener`, `INotificationService` |
| `review_platform/repositories.py` | `InMemoryReviewRepository`, `DatabaseReviewRepository` (SQLAlchemy) |
| `review_platform/models.py` | `User`, `ObjectOfReview`, `Review`, `Moderation`, `Analytics` (ORM-модели) |
| `web/` | Django: `views.py`, `urls.py`, шаблоны экранов |
| `tests/` | pytest: сервисы, репозитории, аутентификация, экраны и переходы |

## Экраны
Э1 `/login/`, Э2 `/register/`, Э3 `/password/recovery/`, Э4 `/password/sent/`, Э5 `/password/new/<токен>/`,
Э6 `/password/changed/`, Э7 `/`, Э8 `/report/`, Э9 `/reviews/new/`, Э10 `/reviews/sent/<id>/`,
Э11 `/reviews/my/`, Э12 `/reviews/my/<id>/`, Э13 `/moderation/`, Э14 `/moderation/<id>/`,
Э15 `/moderation/published/`, Э16 `/moderation/rejected/<id>/`.

## Допущения
- Для Э6 макета нет — оформлен в том же стиле.
- «Положительные / нейтральные / отрицательные» в отчёте считаются по оценке (4–5 / 3 / 1–2).
- Добавлены поля `Review.userId/objectId/moderation`, `Moderation.moderatorId/reviewId`, `Analytics.objectId`,
  класс `ObjectOfReviewRepository`, методы `AuthService.getUser/findByEmail/changePassword`, `ReviewService.getReview`.
- Направления развития не реализованы.

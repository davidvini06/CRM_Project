# CRM Project — правила для Claude Code

FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL, JWT-авторизация, фронт — один файл `frontend/crm.html`.

## Структура
- `api/` — роутеры (clients, deals, tasks, users, permissions)
- `auth/` — логин/регистрация, JWT, `get_current_user`, `check_permissions`
- `models/` — SQLAlchemy-модели, `schema/` — Pydantic-схемы
- `seed.py` — роли и матрица прав `PERMISSIONS` (источник правды — таблица ролей в README)
- `tests/` — pytest на SQLite в памяти, `get_db` подменяется в `conftest.py`

## Команды
- Тесты: `pytest`
- Линтер: `ruff check .` (автоисправление — `ruff check --fix .`), форматирование: `ruff format .`
- Сервер: `uvicorn main:app --reload`
- Миграции: `alembic revision --autogenerate -m "..."`, затем `alembic upgrade head`

## Правила
- Каждый эндпоинт, кроме `/login` и `/register`, начинается с `check_permissions(user, '<resource>', '<action>', db)`.
- PUT обновляет только переданные поля: `update.model_dump(exclude_unset=True, exclude_none=True)`.
- Все эндпоинты возвращают Pydantic-схему через `response_model` — модель User наружу не отдаём (там `hashed_password`).
- Меняешь права — правь `PERMISSIONS` в `seed.py` и таблицу в README одновременно.
- Новая NOT NULL колонка в миграции — только с `server_default`, иначе миграция упадёт на непустой таблице.
- Не редактируй уже применённые миграции — создавай новую.
  Исключение: если миграция не может примениться (падает на базе с данными) —
  чинить саму ревизию, иначе Alembic до новой не дойдёт. Объяснить в описании PR.
- Багфикс начинается с теста, который этот баг воспроизводит.
- Перед тем как сказать «готово», запусти `pytest`.

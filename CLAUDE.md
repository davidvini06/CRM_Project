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
- Миграции: `alembic revision --autogenerate -m "..."`, прочитать сгенерированный файл, затем `alembic upgrade head`
- Проверка, что модели совпадают с миграциями: `alembic check` (то же делает CI в job `migrations-postgres`)
- Установка для разработки: `pip install -r requirements-dev.txt`

## Зависимости
- Руками правим только `requirements.in` (приложение) и `requirements-dev.in` (тесты, линтер).
  `requirements.txt` и `requirements-dev.txt` генерирует pip-compile — вручную их не редактируем.
- После правки `.in` — оба файла, по порядку (dev зависит от `requirements.txt`):
  `pip-compile --strip-extras requirements.in`, затем `pip-compile --strip-extras requirements-dev.in`.
  Коммитим `.in` и `.txt` вместе.
- Обновление: `--upgrade-package <пакет>` (один) или `--upgrade` (все) — для обоих файлов, в том же порядке.

## Хук ruff
После каждого Edit/Write хук `.claude/hooks/ruff_after_edit.py` (подключён в `.claude/settings.json`)
запускает для изменённого `.py`-файла `ruff format` и `ruff check --fix`.
- Если ruff не смог исправить всё сам, хук возвращает код 2 и вывод ruff — исправь эти ошибки
  в том же файле, не отключая правила.
- Файлы из `extend-exclude` в `pyproject.toml` (`alembic/versions`) хук не трогает:
  ruff запускается с `--force-exclude`, иначе явно переданный файл проверялся бы несмотря на exclude.
- ruff берётся из `.venv/bin/ruff`, если он есть, иначе из PATH.
- Тесты хука: `tests/test_ruff_hook.py`.

## Хук guard_db_commands
Перед каждой Bash-командой хук `.claude/hooks/guard_db_commands.py` (PreToolUse, matcher `Bash`,
подключён в `.claude/settings.json`) проверяет текст команды и возвращает `permissionDecision: "ask"` —
Claude Code спрашивает пользователя.
- Цепочки (`&&`, `||`, `;`, `|`) и многострочные команды делятся на части. Опасна часть, которая
  начинается (после присваиваний `X=y`) с одной из команд ниже.
- `alembic upgrade|downgrade|stamp` (кроме `--sql` — офлайн) и `python seed.py` — спрашивает, если
  у этой же части нет явного `DATABASE_URL=...`: иначе команда пойдёт в базу из `.env`.
  `export DATABASE_URL=... && alembic upgrade head` тоже спросит: если export не выполнится,
  upgrade возьмёт базу из `.env`.
- `dropdb`, а также `psql`, если где-либо в команде есть DROP/TRUNCATE/DELETE/UPDATE/ALTER (без учёта
  регистра; heredoc, `echo ... | psql`), — спрашивает всегда: они не читают `DATABASE_URL`.
- С переменной или для безопасных команд хук ничего не решает (exit 0 без вывода) —
  работают обычные правила разрешений.
- Это страховка от случайностей (проверка текста команды), а не защита от намеренного обхода:
  скрипт-обёртка, `eval`, переменная с именем команды и т.п. её проходят.
- Тесты хука: `tests/test_guard_db_hook.py`.

## Правила
- Каждый эндпоинт, кроме `/login` и `/register`, начинается с `check_permissions(user, '<resource>', '<action>', db)`.
  Исключение: `GET /me` и `GET /permissions` — только `get_current_user`: доступны любому вошедшему и отдают только данные о нём самом.
  Исключение: PUT `/tasks/{id}` проверяет права через `check_task_update` — кроме `can_update` учитывает `can_update_own` (status своих задач), которое `check_permissions` выразить не может.
- PUT обновляет только переданные поля: `update.model_dump(exclude_unset=True, exclude_none=True)`.
- Все эндпоинты возвращают Pydantic-схему через `response_model` — модель User наружу не отдаём (там `hashed_password`).
- Меняешь права — правь `PERMISSIONS` в `seed.py` и таблицу в README одновременно.
- Сгенерированную миграцию всегда читать перед применением: autogenerate может предложить лишнее
  (например, удалить таблицы) или пропустить нужное (данные, `server_default`).
- Перед коммитом изменений в `models/` — `alembic check` (после `alembic upgrade head`):
  должно быть «No new upgrade operations detected».
- Новая NOT NULL колонка в миграции — только с `server_default`, иначе миграция упадёт на непустой таблице.
- Не редактируй уже применённые миграции — создавай новую.
  Исключение: если миграция не может примениться (падает на базе с данными) —
  чинить саму ревизию, иначе Alembic до новой не дойдёт. Объяснить в описании PR.
- Любой новый ввод пароля (смена, сброс) проверяет длину ≤72 байт в UTF-8, как `UserCreate`
  (валидатор `password_fits_bcrypt`), — иначе `hash_password` упадёт: bcrypt не принимает пароли длиннее.
- Багфикс начинается с теста, который этот баг воспроизводит.
- Перед тем как сказать «готово», запусти `pytest`.

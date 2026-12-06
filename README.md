# CRM Project

[![CI](https://github.com/davidvini06/CRM_Project/actions/workflows/ci.yml/badge.svg)](https://github.com/davidvini06/CRM_Project/actions/workflows/ci.yml)

Внутренняя CRM-система для управления клиентами, сделками и задачами. Бэкенд на FastAPI, фронтенд на чистом HTML/JS.

## Стек

- **Backend:** Python, FastAPI, SQLAlchemy, Alembic, PostgreSQL
- **Auth:** JWT токены, bcrypt хэширование паролей
- **Frontend:** HTML, CSS, JavaScript (без фреймворков)

## Функционал

- Регистрация и авторизация пользователей
- Ролевая система доступа (Admin, Manager, Executor, Need Assignment)
- Управление клиентами, сделками и задачами
- Назначение ролей пользователям (только Admin)
- Проверка прав доступа на каждое действие

## Структура проекта

```
CRM_Project/
├── api/                  # Роуты
│   ├── users.py
│   ├── clients.py
│   ├── deals.py
│   ├── tasks.py
│   └── permissions.py
├── auth/                 # Авторизация
│   ├── password.py
│   ├── token.py
│   ├── dependencies.py
│   └── router.py
├── models/               # SQLAlchemy модели
│   ├── users.py
│   ├── clients.py
│   ├── deals.py
│   ├── tasks.py
│   ├── roles.py
│   └── access.py
├── schema/               # Pydantic схемы
│   ├── users.py
│   ├── clients.py
│   ├── deals.py
│   └── tasks.py
├── frontend/
│   └── crm.html          # Фронтенд
├── tests/                # pytest
├── alembic/              # Миграции
├── main.py
├── database.py
├── config.py
├── seed.py               # Роли и матрица прав
├── requirements.txt
├── CLAUDE.md             # Правила проекта для Claude Code
└── .env
```

## Установка и запуск

### 1. Клонировать репозиторий

```bash
git clone https://github.com/davidvini06/CRM_Project.git
cd CRM_Project
```

### 2. Установить зависимости

```bash
pip install -r requirements.txt
```

### 3. Создать `.env` файл

```
DATABASE_URL=postgresql://postgres:your_password@localhost:5432/crmdb
SECRET_KEY=your_secret_key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

`SECRET_KEY` — ключ подписи JWT, не короче 32 символов. Сгенерировать: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

`CORS_ORIGINS` — необязательный JSON-список адресов фронта, которым разрешено обращаться к API. По умолчанию `["http://localhost:3000", "http://127.0.0.1:3000"]`. Для продакшена укажи свой домен, например `CORS_ORIGINS=["https://crm.example.com"]`.

`LOG_LEVEL` — уровень логов приложения: `DEBUG`, `INFO`, `WARNING`, `ERROR` или `CRITICAL` (регистр не важен). По умолчанию `INFO`. Меняется в `.env`, например `LOG_LEVEL=DEBUG`, или при запуске: `LOG_LEVEL=DEBUG uvicorn main:app --reload`. Логи самого uvicorn (запуск, access-лог) настраиваются отдельно его флагом `--log-level`.

### 4. Создать базу данных

```bash
psql -U postgres -c "CREATE DATABASE crmdb;"
```

### 5. Применить миграции

```bash
alembic upgrade head
```

### 6. Заполнить базу начальными данными (можно запускать повторно — права обновятся)

```bash
python3 seed.py
```

### 7. Запустить сервер

```bash
uvicorn main:app --reload
```

API доступно на `http://localhost:8000`  
Документация: `http://localhost:8000/docs`

### 8. Открыть фронтенд

Открой `frontend/crm.html` через любой локальный сервер, например:

```bash
cd frontend
python3 -m http.server 3000
```

Затем перейди на `http://localhost:3000/crm.html`

## Тесты

```bash
pytest
```

Линтер и форматтер — [ruff](https://docs.astral.sh/ruff/), настройки в `pyproject.toml`:

```bash
ruff check .           # проверить код
ruff check --fix .     # исправить то, что ruff умеет сам
ruff format .          # отформатировать код
ruff format --check .  # только проверить форматирование (для CI)
```

Версия ruff зафиксирована в `requirements.txt`, чтобы форматирование у всех совпадало.

Коммит с массовым форматированием указан в `.git-blame-ignore-revs`, чтобы `git blame` показывал настоящего автора строки. GitHub учитывает этот файл сам, локально его нужно включить один раз:

```bash
git config blame.ignoreRevsFile .git-blame-ignore-revs
```

Тесты используют SQLite в памяти, PostgreSQL для них не нужен. Покрыто: матрица прав всех ролей, авторизация (деактивация, логин, регистрация), частичное обновление сущностей, создание сделок и задач.

## Роли

| Роль | Клиенты | Сделки | Задачи | Пользователи |
|------|---------|--------|--------|--------------|
| Admin | Полный доступ | Полный доступ | Полный доступ | Полный доступ |
| Manager | Чтение, создание | Чтение, создание | Чтение, создание | — |
| Executor | Только чтение | Только чтение | Только чтение | — |
| Need Assignment | — | — | — | — |

> После регистрации пользователь получает роль **Need Assignment**. Администратор назначает нужную роль через раздел "Пользователи".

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
- Списки (`/clients/`, `/deals/`, `/tasks/`, `/users/`) постраничные: `?skip=&limit=` (по умолчанию 50, максимум 100), общее количество — в заголовке `X-Total-Count`; порядок — новые первыми (по убыванию `id`)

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
├── requirements.in       # Рабочие зависимости (правим руками)
├── requirements.txt      # Сгенерирован pip-compile из requirements.in
├── requirements-dev.in   # Зависимости для разработки (правим руками)
├── requirements-dev.txt  # Сгенерирован pip-compile: рабочие + dev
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

Для разработки — всё, включая pytest и ruff:

```bash
pip install -r requirements-dev.txt
```

На сервере — только то, что нужно приложению:

```bash
pip install -r requirements.txt
```

Версии в обоих файлах закреплены, подробнее — в разделе «Зависимости».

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

Обычный `pytest` E2E-тесты не запускает (маркер `e2e` исключён в `pyproject.toml`).

### E2E-тесты (Playwright)

Браузерные тесты в `tests/e2e/`. Фикстура сама создаёт временную SQLite-базу с ролями и админом, поднимает бэкенд на `:8000` и фронт на `:3000`, а после тестов их останавливает. Порты фиксированные: фронт ходит в API по адресу `http://localhost:8000`, а CORS разрешён для `http://localhost:3000`. Поэтому перед запуском остановите свой dev-сервер, иначе тесты сообщат, что порт занят.

Один раз — поставить браузер (pytest-playwright уже есть в `requirements-dev.txt`):

```bash
playwright install chromium
```

Запуск:

```bash
pytest -m e2e                 # без окна браузера
pytest -m e2e --headed        # с окном браузера
```

Трейсы и скриншоты упавших тестов (так запускает CI):

```bash
pytest -m e2e --tracing retain-on-failure --screenshot only-on-failure --output test-results
playwright show-trace test-results/<папка теста>/trace.zip
```

В CI при падении E2E эти файлы прикладываются к запуску как artifact `playwright-test-results`.

Линтер и форматтер — [ruff](https://docs.astral.sh/ruff/), настройки в `pyproject.toml`:

```bash
ruff check .           # проверить код
ruff check --fix .     # исправить то, что ruff умеет сам
ruff format .          # отформатировать код
ruff format --check .  # только проверить форматирование (для CI)
```

Версия ruff зафиксирована в `requirements-dev.in`, чтобы форматирование у всех совпадало.

Коммит с массовым форматированием указан в `.git-blame-ignore-revs`, чтобы `git blame` показывал настоящего автора строки. GitHub учитывает этот файл сам, локально его нужно включить один раз:

```bash
git config blame.ignoreRevsFile .git-blame-ignore-revs
```

Тесты используют SQLite в памяти, PostgreSQL для них не нужен. Покрыто: матрица прав всех ролей, авторизация (деактивация, логин, регистрация), частичное обновление сущностей, создание сделок и задач.

## Роли

| Роль | Клиенты | Сделки | Задачи | Пользователи |
|------|---------|--------|--------|--------------|
| Admin | Полный доступ | Полный доступ | Полный доступ | Полный доступ |
| Manager | Чтение, создание, изменение | Чтение, создание, изменение | Чтение, создание, изменение | — |
| Executor | Только чтение | Только чтение | Чтение; изменение только статуса своих задач | — |
| Need Assignment | — | — | — | — |

> «Свои задачи» исполнителя — назначенные на него (`assigned_to_id`). При переназначении задачи право менять её статус переходит новому исполнителю. Запрос, который вместе со статусом меняет другие поля, отклоняется целиком (403). Удаление — только у Admin.

> После регистрации пользователь получает роль **Need Assignment**. Администратор назначает нужную роль через раздел "Пользователи".

## Зависимости

Версии закреплены через [pip-tools](https://pip-tools.readthedocs.io/): руками правятся только `.in`-файлы, `.txt` генерирует `pip-compile`.

| Файл | Что в нём |
|---|---|
| `requirements.in` | рабочие зависимости приложения |
| `requirements.txt` | сгенерирован: все рабочие пакеты, включая транзитивные, с точными версиями |
| `requirements-dev.in` | pytest, httpx, ruff плюс `-r requirements.in` и `-c requirements.txt` |
| `requirements-dev.txt` | сгенерирован: рабочие пакеты в тех же версиях, что в `requirements.txt`, плюс dev-пакеты |

`-r requirements.in` включает рабочие пакеты в dev-файл, `-c requirements.txt` закрепляет их на тех же версиях, что и на сервере.

pip-tools ставится отдельно: `pip install pip-tools`. Компилировать нужно под тем же Python, что и в CI (3.14): версия Python записана в шапке `.txt`-файлов.

### Добавить пакет

1. Дописать пакет в `requirements.in` (нужен приложению) или в `requirements-dev.in` (только для тестов и разработки).
2. Сгенерировать файлы — всегда оба и в этом порядке, потому что dev-файл зависит от `requirements.txt`:

   ```bash
   pip-compile --strip-extras requirements.in
   pip-compile --strip-extras requirements-dev.in
   ```

3. Поставить: `pip install -r requirements-dev.txt`.
4. Закоммитить `.in` и `.txt` вместе.

`--strip-extras` обязателен: `requirements.txt` служит файлом ограничений (`-c`), а pip не принимает extras вроде `uvicorn[standard]` в ограничениях.

### Обновить версии

Один пакет:

```bash
pip-compile --strip-extras --upgrade-package fastapi requirements.in
pip-compile --strip-extras --upgrade-package fastapi requirements-dev.in
```

Все пакеты сразу:

```bash
pip-compile --strip-extras --upgrade requirements.in
pip-compile --strip-extras --upgrade requirements-dev.in
```

Затем `pip install -r requirements-dev.txt`, `pytest` и коммит обоих `.txt`.

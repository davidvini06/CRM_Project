"""Инфраструктура E2E-тестов: временная база, бэкенд на :8000 и фронт на :3000.

Порты фиксированные: фронт ходит в API по зашитому адресу http://localhost:8000,
а CORS разрешён только для http://localhost:3000.

Серверы и база общие на всю сессию. Поэтому каждый тест создаёт свои данные
с уникальным суффиксом (unique_suffix) и проверяет только их — тогда тесты
не зависят друг от друга и от порядка запуска.
"""

import os
import socket
import subprocess
import sys
import time
import uuid
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from auth.password import hash_password
from database import Base
from models import Client, Deal, Role, User
from models.deals import DealStatus
from seed import seed

PROJECT_ROOT = Path(__file__).resolve().parents[2]
API_PORT = 8000
FRONTEND_PORT = 3000
STARTUP_TIMEOUT = 30  # секунд на запуск одного сервера
STOP_TIMEOUT = 5  # секунд на штатную остановку, потом kill


@dataclass(frozen=True)
class E2EServers:
    frontend_url: str
    admin_email: str
    admin_password: str
    db_url: str


@dataclass(frozen=True)
class E2EUser:
    id: int
    email: str
    password: str


@dataclass(frozen=True)
class E2EDeal:
    id: int
    title: str


def unique_suffix() -> str:
    return uuid.uuid4().hex[:8]


def _port_is_busy(port: int) -> bool:
    try:
        with socket.create_connection(("localhost", port), timeout=0.5):
            return True
    except OSError:
        return False


def _log_tail(log_path: Path, lines: int = 30) -> str:
    text = log_path.read_text(errors="replace") if log_path.exists() else ""
    return "\n".join(text.splitlines()[-lines:])


def _start(stack: ExitStack, name: str, args: list[str], port: int, env: dict, log_dir: Path):
    log_path = log_dir / f"{name}.log"
    log_file = stack.enter_context(open(log_path, "w"))
    proc = subprocess.Popen(
        args, cwd=PROJECT_ROOT, env=env, stdout=log_file, stderr=subprocess.STDOUT
    )
    stack.callback(_stop, proc)  # остановка при выходе из ExitStack, в том числе при ошибке

    deadline = time.monotonic() + STARTUP_TIMEOUT
    while not _port_is_busy(port):
        if proc.poll() is not None:
            pytest.fail(
                f"{name} завершился при запуске (код {proc.returncode}). "
                f"Лог {log_path}:\n{_log_tail(log_path)}",
                pytrace=False,
            )
        if time.monotonic() > deadline:
            pytest.fail(
                f"{name} не начал отвечать на порту {port} за {STARTUP_TIMEOUT} с. "
                f"Лог {log_path}:\n{_log_tail(log_path)}",
                pytrace=False,
            )
        time.sleep(0.1)


def _stop(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=STOP_TIMEOUT)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def _prepare_database(db_path: Path, admin_email: str, admin_password: str) -> str:
    db_url = f"sqlite:///{db_path}"
    engine = create_engine(db_url)
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as session:
        seed(session)
        # Админа создаём напрямую: регистрация выдаёт роль need_assignment.
        admin_role = session.query(Role).filter(Role.name == "admin").one()
        session.add(
            User(
                firstname="E2E",
                lastname="Admin",
                email=admin_email,
                hashed_password=hash_password(admin_password),
                role_id=admin_role.id,
                is_active=True,
            )
        )
        session.commit()
    engine.dispose()
    return db_url


@pytest.fixture(scope="session")
def e2e_servers(tmp_path_factory, pytestconfig) -> E2EServers:
    busy = [port for port in (API_PORT, FRONTEND_PORT) if _port_is_busy(port)]
    if busy:
        pytest.fail(
            f"Порт(ы) {', '.join(map(str, busy))} уже заняты. E2E-тестам нужны свободные "
            f":{API_PORT} (бэкенд) и :{FRONTEND_PORT} (фронт) — остановите запущенный "
            "dev-сервер (uvicorn, python -m http.server) и запустите тесты снова.",
            pytrace=False,
        )

    work_dir = tmp_path_factory.mktemp("e2e")
    # Логи серверов — в папку артефактов Playwright (--output, по умолчанию test-results),
    # чтобы CI прикладывал их к упавшему запуску вместе с трейсами. Папку очищает
    # autouse-фикстура pytest-playwright, а она выполняется раньше этой.
    log_dir = Path(pytestconfig.getoption("--output")).absolute() / "e2e-logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    admin_email, admin_password = "admin@e2e.test", "e2e-admin-password"
    db_url = _prepare_database(work_dir / "e2e.db", admin_email, admin_password)

    env = {
        **os.environ,
        "DATABASE_URL": db_url,
        "SECRET_KEY": "e2e-test-secret-key-at-least-32-bytes-long",
        "CORS_ORIGINS": f'["http://localhost:{FRONTEND_PORT}"]',
    }
    python = sys.executable
    with ExitStack() as stack:
        _start(
            stack,
            "uvicorn",
            [python, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(API_PORT)],
            API_PORT,
            env,
            log_dir,
        )
        _start(
            stack,
            "http.server",
            [
                python,
                "-m",
                "http.server",
                str(FRONTEND_PORT),
                "--bind",
                "127.0.0.1",
                "--directory",
                str(PROJECT_ROOT / "frontend"),
            ],
            FRONTEND_PORT,
            env,
            log_dir,
        )
        yield E2EServers(
            frontend_url=f"http://localhost:{FRONTEND_PORT}/crm.html",
            admin_email=admin_email,
            admin_password=admin_password,
            db_url=db_url,
        )


@pytest.fixture(scope="session")
def _e2e_engine(e2e_servers):
    engine = create_engine(e2e_servers.db_url)
    yield engine
    engine.dispose()


@pytest.fixture
def e2e_db(_e2e_engine) -> Session:
    """Сессия SQLAlchemy к базе, с которой работают серверы: подготовка данных и проверки.

    Для проверок после действий в браузере запрашивайте значения колонок
    (select(...)), а не объекты, созданные в этом же тесте: объекты кэшируются в сессии.
    """
    with sessionmaker(bind=_e2e_engine, expire_on_commit=False)() as session:
        yield session


@pytest.fixture
def make_e2e_user(e2e_db):
    """Создаёт пользователя с ролью role_name напрямую в базе сессии."""

    def _make(role_name: str, *, is_active: bool = True) -> E2EUser:
        suffix = unique_suffix()
        email = f"{role_name}-{suffix}@e2e.test"
        password = f"e2e-password-{suffix}"
        role = e2e_db.query(Role).filter(Role.name == role_name).one()
        user = User(
            firstname=f"E2E {role_name}",
            lastname=suffix,
            email=email,
            hashed_password=hash_password(password),
            role_id=role.id,
            is_active=is_active,
        )
        e2e_db.add(user)
        e2e_db.commit()
        return E2EUser(id=user.id, email=email, password=password)

    return _make


@pytest.fixture
def make_e2e_deal(e2e_db, e2e_servers):
    """Создаёт клиента и сделку (ответственный — админ) напрямую в базе сессии."""

    def _make() -> E2EDeal:
        suffix = unique_suffix()
        admin_id = e2e_db.query(User.id).filter(User.email == e2e_servers.admin_email).scalar()
        client = Client(
            firstname="E2E",
            lastname=f"Client {suffix}",
            email=f"client-{suffix}@example.com",
            phone=f"+7{uuid.uuid4().int % 10**10:010d}",
            assigned_to=admin_id,
        )
        e2e_db.add(client)
        e2e_db.flush()
        deal = Deal(
            title=f"E2E deal {suffix}",
            client_id=client.id,
            status=DealStatus.NEW,
            assigned_to=admin_id,
        )
        e2e_db.add(deal)
        e2e_db.commit()
        return E2EDeal(id=deal.id, title=deal.title)

    return _make


def login(
    page: Page, servers: E2EServers, email: str, password: str, *, open_page: bool = True
) -> None:
    """Открывает страницу, заполняет форму входа и нажимает «Войти».

    Результат не проверяет: вход может быть и неуспешным — проверяет вызывающий.
    open_page=False — войти на уже открытой странице, без перезагрузки (например,
    после выхода): перезагрузка сама сбросила бы состояние фронта.
    """
    if open_page:
        page.goto(servers.frontend_url)
    page.locator("#login-email").fill(email)
    page.locator("#login-password").fill(password)
    page.get_by_role("button", name="Войти", exact=True).click()


@pytest.fixture
def admin_page(page: Page, e2e_servers) -> Page:
    """Страница с залогиненным админом, права уже загружены."""
    login(page, e2e_servers, e2e_servers.admin_email, e2e_servers.admin_password)
    # «Пользователи» появляются только после ответа /permissions: интерфейс готов.
    expect(page.locator("#nav-users")).to_be_visible()
    return page

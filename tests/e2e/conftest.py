"""Инфраструктура E2E-тестов: временная база, бэкенд на :8000 и фронт на :3000.

Порты фиксированные: фронт ходит в API по зашитому адресу http://localhost:8000,
а CORS разрешён только для http://localhost:3000.
"""

import os
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from auth.password import hash_password
from database import Base
from models import Role, User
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
        )

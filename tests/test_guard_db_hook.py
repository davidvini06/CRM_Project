"""Хук .claude/hooks/guard_db_commands.py: запуск как в Claude Code, через stdin JSON."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HOOK = PROJECT_ROOT / ".claude" / "hooks" / "guard_db_commands.py"
SETTINGS = PROJECT_ROOT / ".claude" / "settings.json"

URL = "DATABASE_URL=sqlite:////tmp/x.db"


def run_hook(command):
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": command, "description": "test"},
    }
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(PROJECT_ROOT)}
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )


def assert_ask(result):
    assert result.returncode == 0, result.stderr
    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert output["hookEventName"] == "PreToolUse"
    assert output["permissionDecision"] == "ask"
    return output["permissionDecisionReason"]


def assert_no_decision(result):
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert result.stderr == ""


# Без DATABASE_URL идут в базу из .env; с явным DATABASE_URL — без решения.
URL_GUARDED = [
    "alembic upgrade head",
    "alembic downgrade -1",
    "alembic stamp head",
    "alembic -c alembic.ini upgrade head",
    ".venv/bin/alembic upgrade head",
    "python seed.py",
    "python3 ./seed.py",
    ".venv/bin/python seed.py",
    "python -u seed.py",
    "python -m seed",
]

# psql и dropdb не читают DATABASE_URL: всегда "ask".
ALWAYS_ASK = [
    "dropdb crm",
    'psql -c "DROP TABLE users"',
    "psql crm -c 'truncate deals'",
    'psql -c "DELETE FROM clients"',
    'psql -c "Update users SET role_id = 1"',
    'psql -c "ALTER TABLE users ADD x int"',
]


@pytest.mark.parametrize("command", URL_GUARDED)
def test_dangerous_without_url_asks(command):
    reason = assert_ask(run_hook(command))
    assert ".env" in reason
    assert "DATABASE_URL" in reason


@pytest.mark.parametrize("command", URL_GUARDED)
def test_dangerous_with_url_has_no_decision(command):
    assert_no_decision(run_hook(f"{URL} {command}"))


@pytest.mark.parametrize("command", ALWAYS_ASK)
@pytest.mark.parametrize("prefix", ["", f"{URL} ", "DATABASE_URL=x "])
def test_psql_and_dropdb_ask_even_with_url(command, prefix):
    reason = assert_ask(run_hook(prefix + command))
    assert "не читают DATABASE_URL" in reason


def test_psql_drop_with_url_asks():
    assert_ask(run_hook('DATABASE_URL=x psql -c "DROP TABLE t"'))


@pytest.mark.parametrize(
    "command",
    [
        "pytest",
        "pytest tests/test_seed.py -q",
        f"{URL} alembic check",
        "alembic check",
        "alembic history",
        'psql -c "SELECT * FROM users"',
        "ruff check . && ruff format --check .",
        "git status",
        'git commit -m "alembic upgrade head"',
        "grep dropdb",
        "grep -rn dropdb .",
        'echo "python seed.py"',
        "alembic upgrade head --sql",
        "alembic downgrade 0002:0001 --sql",
        # SQL-слова есть, но ни одна часть не начинается с psql.
        'git commit -m "drop unused code"',
        "grep -i delete api/*.py",
    ],
)
def test_safe_commands_have_no_decision(command):
    assert_no_decision(run_hook(command))


@pytest.mark.parametrize(
    "command",
    [
        "cd x && alembic downgrade -1",
        "ruff check .; alembic upgrade head",
        "git pull || alembic upgrade head",
        "echo start | python seed.py",
        "ruff check .\nalembic upgrade head",
        "alembic \\\n  upgrade head",
        "psql crm <<'EOF'\nselect 1;\ndrop table users;\nEOF",
        "echo 'DELETE FROM users' | psql crm",
    ],
)
def test_chains_and_multiline_ask(command):
    assert_ask(run_hook(command))


@pytest.mark.parametrize(
    "command",
    [
        # Переменная задана только для другой команды цепочки —
        # alembic upgrade её не получит и пойдёт в базу из .env.
        f"{URL} alembic check && alembic upgrade head",
        f"export {URL} && alembic upgrade head",
        f"export {URL}\nalembic upgrade head",
        # Пустое значение — не явный адрес.
        "DATABASE_URL= alembic upgrade head",
    ],
)
def test_url_must_be_set_for_the_dangerous_command_itself(command):
    assert_ask(run_hook(command))


def test_url_inside_chain_for_each_dangerous_command():
    command = f"cd x && {URL} alembic upgrade head && {URL} python seed.py"
    assert_no_decision(run_hook(command))


def test_separator_inside_quotes_does_not_split():
    # Без учёта кавычек «alembic upgrade head"» стал бы отдельной частью.
    assert_no_decision(run_hook('echo "x; alembic upgrade head"'))


def test_non_bash_payload_is_ignored():
    payload = {"tool_name": "Edit", "tool_input": {"file_path": "seed.py"}}
    result = subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert_no_decision(result)


def test_hook_is_registered_for_bash_and_ruff_hook_kept():
    hooks = json.loads(SETTINGS.read_text())["hooks"]
    pre = [
        h["command"]
        for group in hooks["PreToolUse"]
        if group["matcher"] == "Bash"
        for h in group["hooks"]
    ]
    assert any("guard_db_commands.py" in c for c in pre)
    post = [h["command"] for group in hooks["PostToolUse"] for h in group["hooks"]]
    assert any("ruff_after_edit.py" in c for c in post)

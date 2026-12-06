#!/usr/bin/env python3
"""PostToolUse-хук Claude Code: ruff format + ruff check --fix для отредактированного .py-файла.

Вход: JSON в stdin, путь к файлу — tool_input.file_path.
Выход: 0 — всё чисто (или файл не .py / вне $CLAUDE_PROJECT_DIR / исключён в pyproject.toml);
       2 — остались ошибки, которые ruff не исправил: вывод ruff идёт в stderr,
           и Claude Code показывает его Claude, чтобы тот исправил код.

Почему --force-exclude: когда ruff получает путь к файлу явно, он проверяет его,
даже если файл попадает под exclude/extend-exclude из pyproject.toml (exclude
действует только при обходе каталогов). С --force-exclude исключения применяются
и к явно переданным путям: для alembic/versions ruff ничего не делает и выходит с 0.

Только стандартная библиотека, совместимо с Python 3.9+.
"""

import json
import os
import shutil
import subprocess
import sys


def find_ruff():
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR", "")
    venv_ruff = os.path.join(project_dir, ".venv", "bin", "ruff")
    if project_dir and os.access(venv_ruff, os.X_OK):
        return venv_ruff
    return shutil.which("ruff")


def is_outside_project(file_path):
    """True, если файл лежит вне $CLAUDE_PROJECT_DIR (без переменной — не пропускаем)."""
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR")
    if not project_dir:
        return False
    # realpath: на macOS /var — симлинк на /private/var, сравниваем настоящие пути.
    project = os.path.realpath(project_dir)
    target = os.path.realpath(file_path)
    return os.path.commonpath([project, target]) != project


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    file_path = (payload.get("tool_input") or {}).get("file_path") or ""
    if not file_path.endswith(".py") or not os.path.isfile(file_path):
        return 0
    if is_outside_project(file_path):
        return 0

    ruff = find_ruff()
    if ruff is None:
        print("ruff_after_edit: ruff не найден (ни в .venv, ни в PATH)", file=sys.stderr)
        return 1  # не блокирует Claude, но видно пользователю

    subprocess.run(
        [ruff, "format", "--force-exclude", "--quiet", file_path],
        capture_output=True,
        text=True,
    )
    check = subprocess.run(
        [ruff, "check", "--fix", "--force-exclude", "--quiet", file_path],
        capture_output=True,
        text=True,
    )
    if check.returncode != 0:
        sys.stderr.write(check.stdout + check.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Хук Claude Code .claude/hooks/ruff_after_edit.py: запуск как в Claude Code, через stdin JSON."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HOOK = PROJECT_ROOT / ".claude" / "hooks" / "ruff_after_edit.py"

UNFORMATTED = "x=1\ny =  [1,2,\n3]\n"
FORMATTED = "x = 1\ny = [1, 2, 3]\n"
UNFIXABLE = "print(undefined_name)\n"  # F821: ruff не может исправить сам


def run_hook(file_path, project_dir):
    payload = {"tool_name": "Edit", "tool_input": {"file_path": str(file_path)}}
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project_dir)}
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )


def test_clean_file_is_formatted_and_passes(tmp_path):
    f = tmp_path / "clean.py"
    f.write_text(UNFORMATTED)

    result = run_hook(f, project_dir=tmp_path)

    assert result.returncode == 0, result.stderr
    assert f.read_text() == FORMATTED


def test_unfixable_error_blocks_with_ruff_output(tmp_path):
    f = tmp_path / "broken.py"
    f.write_text(UNFIXABLE)

    result = run_hook(f, project_dir=tmp_path)

    assert result.returncode == 2
    assert "F821" in result.stderr
    assert "undefined_name" in result.stderr


def test_non_python_file_is_ignored(tmp_path):
    f = tmp_path / "notes.txt"
    f.write_text(UNFIXABLE)

    result = run_hook(f, project_dir=tmp_path)

    assert result.returncode == 0
    assert result.stderr == ""
    assert f.read_text() == UNFIXABLE


def test_excluded_migration_is_not_touched(tmp_path):
    # Отдельный «проект» с настоящим pyproject.toml: ruff ищет настройки от пути файла вверх.
    shutil.copy(PROJECT_ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    versions = tmp_path / "alembic" / "versions"
    versions.mkdir(parents=True)
    f = versions / "0001_old.py"
    f.write_text(UNFORMATTED + UNFIXABLE)

    result = run_hook(f, project_dir=tmp_path)

    assert result.returncode == 0, result.stderr
    assert f.read_text() == UNFORMATTED + UNFIXABLE


def test_file_outside_project_is_skipped(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    f = tmp_path / "outside.py"
    f.write_text(UNFORMATTED + UNFIXABLE)

    result = run_hook(f, project_dir=project)

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert f.read_text() == UNFORMATTED + UNFIXABLE

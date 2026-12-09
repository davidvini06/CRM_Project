#!/usr/bin/env python3
"""PreToolUse-хук Claude Code (matcher "Bash"): подтверждение команд, меняющих базу.

Вход: JSON в stdin, команда — tool_input.command.
Выход: всегда код 0.
  - Команда может изменить базу — в stdout JSON с permissionDecision "ask": Claude Code
    покажет пользователю запрос подтверждения с причиной из permissionDecisionReason.
  - Иначе ничего не выводит: решения нет, дальше работают обычные правила разрешений.

Команда делится на части по &&, ||, ;, |, & и переводам строк (вне кавычек).
Опасной считается часть, которая НАЧИНАЕТСЯ (после присваиваний вида X=y) с:
  - alembic upgrade|downgrade|stamp (кроме --sql: офлайн, базу не трогает),
    python seed.py / python -m seed — "ask", если у этой же части нет
    DATABASE_URL=<значение>: иначе команда пойдёт в базу из .env;
  - dropdb — всегда "ask";
  - psql, если где-либо в команде есть DROP/TRUNCATE/DELETE/UPDATE/ALTER (SQL может прийти
    через heredoc на следующих строках или через echo ... | psql) — всегда "ask".
psql и dropdb не читают DATABASE_URL, поэтому переменная для них не исключение.

DATABASE_URL должен стоять в той же части, что и опасная команда: в
`DATABASE_URL=x alembic check && alembic upgrade head` upgrade его не получит.
`export DATABASE_URL=...` в другой части тоже не считается: если export не выполнится,
следующая команда возьмёт базу из .env.

Это страховка от случайностей — проверка текста команды, а не защита от намеренного
обхода (скрипт-обёртка, bash -c, eval и т.п. её проходят).

Только стандартная библиотека, совместимо с Python 3.9+.
"""

import json
import os
import re
import shlex
import sys

ALEMBIC_WRITES = {"upgrade", "downgrade", "stamp"}
PYTHON = re.compile(r"python[\d.]*", re.IGNORECASE)
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
# SQL для psql ищем во всей команде, без учёта регистра.
SQL_WRITE = re.compile(r"\b(drop|truncate|delete|update|alter)\b", re.IGNORECASE)

REASON_ENV = (
    "Команда «{segment}» может изменить базу, но DATABASE_URL для неё не задан явно — "
    "она пойдёт в базу из .env. Если это не нужно, отклони и задай "
    "DATABASE_URL=... в той же команде."
)
REASON_PG = (
    "Команда «{segment}» может удалить или изменить данные. psql и dropdb не читают "
    "DATABASE_URL: они подключаются по своим параметрам (-h/-d, PG*-переменные, "
    "~/.pgpass), и это может быть база из .env. Проверь, к какой базе она пойдёт."
)

SEPARATORS = ("&&", "||", ";", "|", "&", "\n")


def split_segments(command):
    """Делит команду на части по разделителям оболочки вне кавычек."""
    command = command.replace("\\\n", " ")  # продолжение строки через обратный слэш
    segments, current = [], []
    quote = None
    i = 0
    while i < len(command):
        ch = command[i]
        if quote:
            current.append(ch)
            if ch == "\\" and quote == '"' and i + 1 < len(command):
                current.append(command[i + 1])
                i += 1
            elif ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            current.append(ch)
            i += 1
            continue
        if ch == "\\" and i + 1 < len(command):
            current.append(command[i : i + 2])
            i += 2
            continue
        sep = next((s for s in SEPARATORS if command.startswith(s, i)), None)
        if sep:
            segments.append("".join(current))
            current = []
            i += len(sep)
            continue
        current.append(ch)
        i += 1
    segments.append("".join(current))
    return [s.strip() for s in segments if s.strip()]


def tokenize(segment):
    try:
        return shlex.split(segment)
    except ValueError:  # незакрытая кавычка, строка из heredoc и т.п.
        return segment.split()


def classify(segment, command):
    """Причина спросить для части команды, или None."""
    tokens = tokenize(segment)
    has_url = False
    while tokens and ASSIGNMENT.match(tokens[0]):
        name, _, value = tokens.pop(0).partition("=")
        if name == "DATABASE_URL" and value:
            has_url = True
    if not tokens:
        return None
    program = os.path.basename(tokens[0]).lower()
    args = tokens[1:]

    if program == "dropdb":
        return REASON_PG
    if program == "psql":
        return REASON_PG if SQL_WRITE.search(command) else None

    writes_db = False
    if program == "alembic":
        lowered = [a.lower() for a in args]
        writes_db = bool(ALEMBIC_WRITES.intersection(lowered)) and "--sql" not in lowered
    elif PYTHON.fullmatch(program):
        positional = [a for a in args if not a.startswith("-")]
        if args[:2] == ["-m", "seed"]:
            writes_db = True
        elif positional and "-m" not in args:
            writes_db = os.path.basename(positional[0]) == "seed.py"
    if writes_db and not has_url:
        return REASON_ENV
    return None


def find_unguarded(command):
    """(часть команды, причина) для первой опасной части, или None."""
    for segment in split_segments(command):
        reason = classify(segment, command)
        if reason:
            return segment, reason
    return None


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    command = (payload.get("tool_input") or {}).get("command")
    if not isinstance(command, str):
        return 0

    found = find_unguarded(command)
    if found is None:
        return 0

    segment, reason = found
    shown = segment if len(segment) <= 120 else segment[:117] + "..."
    output = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason.format(segment=shown),
        }
    }
    print(json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

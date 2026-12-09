#!/usr/bin/env python3
"""PreToolUse-хук Claude Code (matcher "Bash"): подтверждение команд к базе без DATABASE_URL.

Вход: JSON в stdin, команда — tool_input.command.
Выход: всегда код 0.
  - Команда меняет базу (alembic upgrade/downgrade/stamp, python seed.py, dropdb,
    psql с DROP/TRUNCATE/DELETE/UPDATE/ALTER), а у неё самой нет DATABASE_URL=<значение>:
    в stdout JSON с permissionDecision "ask". Claude Code покажет пользователю запрос
    подтверждения с причиной из permissionDecisionReason.
  - Иначе ничего не выводит: решения нет, дальше работают обычные правила разрешений.

Цепочки: команда делится на части по &&, ||, ;, |, & и переводам строк (вне кавычек),
DATABASE_URL должен стоять в той же части, что и опасная команда: в
`DATABASE_URL=x alembic check && alembic upgrade head` upgrade его не получит.
`export DATABASE_URL=...` в другой части тоже не считается: если export не выполнится,
следующая команда возьмёт базу из .env.

Это страховка от случайностей — проверка текста команды, а не защита от намеренного
обхода (скрипт-обёртка, переменные, eval и т.п. её проходят).

Только стандартная библиотека, совместимо с Python 3.9+.
"""

import json
import re
import sys

FLAGS = re.IGNORECASE

# Опасные команды внутри одной части цепочки.
DANGEROUS_SEGMENT = [
    re.compile(r"\balembic\b.*\b(upgrade|downgrade|stamp)\b", FLAGS),
    re.compile(r"\bpython[\d.]*\s+(?:\S+\s+)*?(?:\S*/)?seed\.py\b", FLAGS),
    re.compile(r"\bpython[\d.]*\s+-m\s+seed\b", FLAGS),
    re.compile(r"\bdropdb\b", FLAGS),
]
PSQL = re.compile(r"\bpsql\b", FLAGS)
# SQL для psql ищем во всей команде: он может прийти через heredoc на следующих строках
# или через пайп из другой части (echo '...' | psql).
SQL_WRITE = re.compile(r"\b(drop|truncate|delete|update|alter)\b", FLAGS)

# Явный DATABASE_URL с непустым значением: в начале части, после пробела, или внутри
# кавычек (bash -c "DATABASE_URL=... alembic upgrade head").
EXPLICIT_URL = re.compile(r"(?:^|[\s\"'])DATABASE_URL=[^\s;&|]")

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


def is_dangerous(segment, command):
    if any(p.search(segment) for p in DANGEROUS_SEGMENT):
        return True
    return bool(PSQL.search(segment) and SQL_WRITE.search(command))


def find_unguarded(command):
    """Первая опасная часть команды без своего DATABASE_URL, или None."""
    for segment in split_segments(command):
        if is_dangerous(segment, command) and not EXPLICIT_URL.search(segment):
            return segment
    return None


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    command = (payload.get("tool_input") or {}).get("command")
    if not isinstance(command, str):
        return 0

    segment = find_unguarded(command)
    if segment is None:
        return 0

    shown = segment if len(segment) <= 120 else segment[:117] + "..."
    reason = (
        f"Команда «{shown}» может изменить базу, но DATABASE_URL для неё не задан явно — "
        "она пойдёт в базу из .env. Если это не нужно, отклони и задай "
        "DATABASE_URL=... в той же команде."
    )
    output = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason,
        }
    }
    print(json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

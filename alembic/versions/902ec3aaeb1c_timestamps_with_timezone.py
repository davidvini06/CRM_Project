"""timestamps_with_timezone

Revision ID: 902ec3aaeb1c
Revises: a708fb21c20f
Create Date: 2026-12-06 17:30:00.000000

Переводит created_at/updated_at в deals и tasks в TIMESTAMP WITH TIME ZONE.
Существующие значения записывались через datetime.now(), то есть в часовом
поясе машины, на которой работало приложение.

ДОПУЩЕНИЕ: данные создавались приложением, запущенным в Europe/Moscow
(локально на macOS, приложение нигде не деплоилось). Если это не так —
поменять SOURCE_TZ перед применением, иначе все старые записи сдвинутся
на разницу между поясами.

PostgreSQL: ALTER COLUMN ... TYPE ... USING col AT TIME ZONE 'Europe/Moscow'.
Для timestamp без пояса это означает «это время по Москве» -> абсолютный
момент (timestamptz). В downgrade то же выражение делает обратное:
timestamptz -> московское локальное время без пояса. Значения не теряются.

SQLite (тесты): типа «время с поясом» в SQLite нет, даты хранятся строками.
ALTER COLUMN SQLite не умеет, поэтому batch_alter_table пересоздаёт таблицу
с новым типом и копирует строки как есть: значения НЕ переводятся в UTC
и остаются московским временем без смещения. SQLAlchemy при чтении из SQLite
тоже вернёт время без пояса. То есть на SQLite меняется только объявленный
тип колонки, а не данные.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '902ec3aaeb1c'
down_revision: Union[str, Sequence[str], None] = 'a708fb21c20f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SOURCE_TZ = 'Europe/Moscow'
COLUMNS = {'deals': ('created_at', 'updated_at'), 'tasks': ('created_at', 'updated_at')}


def _convert(to_timezone: bool) -> None:
    old_type = sa.DateTime(timezone=not to_timezone)
    new_type = sa.DateTime(timezone=to_timezone)

    if op.get_context().dialect.name == 'postgresql':
        for table, columns in COLUMNS.items():
            for column in columns:
                op.alter_column(
                    table, column,
                    existing_type=old_type,
                    type_=new_type,
                    existing_nullable=False,
                    postgresql_using=f"{column} AT TIME ZONE '{SOURCE_TZ}'",
                )
        return

    # SQLite и прочие: пересоздание таблицы, данные копируются без изменений (см. docstring)
    for table, columns in COLUMNS.items():
        with op.batch_alter_table(table) as batch_op:
            for column in columns:
                batch_op.alter_column(column, existing_type=old_type, type_=new_type,
                                      existing_nullable=False)


def upgrade() -> None:
    """Upgrade schema."""
    _convert(to_timezone=True)


def downgrade() -> None:
    """Downgrade schema."""
    _convert(to_timezone=False)

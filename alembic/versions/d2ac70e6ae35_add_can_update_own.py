"""add_can_update_own

Флаг access_roles_rules.can_update_own: право менять разрешённые поля своих записей
(исполнитель — status своих задач). NOT NULL с server_default false: существующие
правила получают false, seed.py затем выставляет флаги по новой матрице.

Revision ID: d2ac70e6ae35
Revises: 902ec3aaeb1c
Create Date: 2026-12-06 22:22:09.264253

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd2ac70e6ae35'
down_revision: Union[str, Sequence[str], None] = '902ec3aaeb1c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'access_roles_rules',
        sa.Column('can_update_own', sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    """Downgrade schema."""
    # batch_alter_table — для SQLite (тесты), на PostgreSQL это обычный ALTER TABLE.
    with op.batch_alter_table('access_roles_rules') as batch_op:
        batch_op.drop_column('can_update_own')

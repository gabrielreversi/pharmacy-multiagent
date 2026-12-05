"""renomeia a role somente leitura de sql_agent_ro para user_role_db

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-04
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_ROLE = "sql_agent_ro"
NEW_ROLE = "user_role_db"


def upgrade() -> None:
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{OLD_ROLE}')
               AND NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{NEW_ROLE}') THEN
                ALTER ROLE {OLD_ROLE} RENAME TO {NEW_ROLE};
            END IF;
        END
        $$
        """
    )


def downgrade() -> None:
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{NEW_ROLE}')
               AND NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{OLD_ROLE}') THEN
                ALTER ROLE {NEW_ROLE} RENAME TO {OLD_ROLE};
            END IF;
        END
        $$
        """
    )

"""schema vendas, tabela vendas e usuario somente leitura

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-04
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from core.env import required

revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "vendas"
TABLE = "vendas"
READONLY_ROLE = "user_role_db"
PASSWORD_SETTING = "app.user_role_db_password"


def upgrade() -> None:
    op.execute(f"CREATE SCHEMA {SCHEMA}")

    op.create_table(
        TABLE,
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("source_file", sa.String(255), nullable=False),
        sa.Column("sale_id", sa.Integer(), nullable=False),
        sa.Column("product_name", sa.Text(), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("discount_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("sale_date", sa.Date(), nullable=False),
        sa.Column("manufacturer", sa.Text(), nullable=False),
        sa.Column("branch_code", sa.Integer(), nullable=False),
        sa.Column("vendor_code", sa.Integer(), nullable=False),
        sa.Column("payment_form", sa.Integer(), nullable=False),
        sa.UniqueConstraint("source_file", "sale_id", name="uq_vendas_source_file_sale_id"),
        sa.CheckConstraint("price >= 0", name="ck_vendas_price"),
        sa.CheckConstraint("discount_percent >= 0 AND discount_percent <= 100", name="ck_vendas_discount"),
        sa.CheckConstraint("quantity > 0", name="ck_vendas_quantity"),
        schema=SCHEMA,
    )
    op.create_index("ix_vendas_sale_date", TABLE, ["sale_date"], schema=SCHEMA)
    op.create_index("ix_vendas_product_name", TABLE, ["product_name"], schema=SCHEMA)

    _create_readonly_role()


def downgrade() -> None:
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{READONLY_ROLE}') THEN
                DROP OWNED BY {READONLY_ROLE};
            END IF;
        END
        $$
        """
    )
    op.drop_index("ix_vendas_product_name", table_name=TABLE, schema=SCHEMA)
    op.drop_index("ix_vendas_sale_date", table_name=TABLE, schema=SCHEMA)
    op.drop_table(TABLE, schema=SCHEMA)
    op.execute(f"DROP SCHEMA {SCHEMA}")
    op.execute(f"DROP ROLE IF EXISTS {READONLY_ROLE}")


def _create_readonly_role() -> None:
    # A senha entra por parametro (set_config) e e escapada no servidor com format(%L),
    # sem interpolar texto no SQL. A role e global no cluster, entao o create e idempotente.
    password = required("USER_ROLE_DB_PASSWORD")
    op.execute(
        sa.text("SELECT set_config(:name, :value, false)").bindparams(name=PASSWORD_SETTING, value=password)
    )
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{READONLY_ROLE}') THEN
                EXECUTE format('ALTER ROLE {READONLY_ROLE} LOGIN PASSWORD %L', current_setting('{PASSWORD_SETTING}'));
            ELSE
                EXECUTE format('CREATE ROLE {READONLY_ROLE} LOGIN PASSWORD %L', current_setting('{PASSWORD_SETTING}'));
            END IF;
        END
        $$
        """
    )
    op.execute(sa.text("SELECT set_config(:name, '', false)").bindparams(name=PASSWORD_SETTING))

    # Segunda camada de defesa: mesmo que o SQL gerado pelo LLM escape da validacao,
    # a sessao nao escreve e nao fica presa em consultas longas.
    op.execute(f"ALTER ROLE {READONLY_ROLE} SET default_transaction_read_only = on")
    op.execute(f"ALTER ROLE {READONLY_ROLE} SET statement_timeout = '15s'")

    op.execute(f"GRANT USAGE ON SCHEMA {SCHEMA} TO {READONLY_ROLE}")
    op.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA {SCHEMA} TO {READONLY_ROLE}")
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA {SCHEMA} GRANT SELECT ON TABLES TO {READONLY_ROLE}")

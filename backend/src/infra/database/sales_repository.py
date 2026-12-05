import logging
from typing import Any

from infra.database.config import DatabaseConfig, UserRoleDbConfig
from infra.database.session import create_db_engine

logger = logging.getLogger(__name__)


class SalesRepository():
    """Executa consultas na base de vendas com o usuário somente leitura (user_role_db)."""

    def __init__(self, config: UserRoleDbConfig):
        self.engine = create_db_engine(DatabaseConfig(url=config.url))

    @classmethod
    def from_env(cls) -> "SalesRepository":
        return cls(UserRoleDbConfig.from_env())

    def execute(self, sql: str, limit: int) -> list[dict[str, Any]]:
        with self.engine.connect() as connection:
            # exec_driver_sql evita que ":nome" seja lido como parâmetro; o psycopg lê "%" como
            # placeholder, então ele é duplicado para que LIKE '%x%' chegue intacto ao banco.
            result = connection.exec_driver_sql(sql.replace("%", "%%"))
            rows = [dict(row) for row in result.mappings().fetchmany(limit)]
        logger.debug("Consulta executada: %s linha(s) lidas (limite %s)", len(rows), limit)
        return rows

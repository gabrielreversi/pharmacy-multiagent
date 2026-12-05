import logging

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

logger = logging.getLogger(__name__)

ALLOWED_SCHEMA = "vendas"
FORBIDDEN_NODES = (exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Into)


class SqlValidationError(ValueError):
    pass


class SqlValidator():
    """Aceita apenas uma consulta de leitura sobre o schema vendas e devolve o SQL normalizado."""

    def validate(self, sql: str) -> str:
        try:
            statements = sqlglot.parse(sql, dialect="postgres")
        except SqlglotError as exc:
            raise SqlValidationError(f"SQL com sintaxe inválida: {exc}") from exc

        if len(statements) != 1 or statements[0] is None:
            raise SqlValidationError("Gere exatamente uma consulta SELECT.")
        tree = statements[0]

        if not isinstance(tree, exp.Query):
            raise SqlValidationError("Somente consultas SELECT são permitidas.")
        if tree.find(*FORBIDDEN_NODES):
            raise SqlValidationError("Comandos que alteram dados ou criam objetos não são permitidos.")

        cte_names = {cte.alias for cte in tree.find_all(exp.CTE)}
        for table in tree.find_all(exp.Table):
            if table.db == ALLOWED_SCHEMA or (not table.db and table.name in cte_names):
                continue
            raise SqlValidationError(
                f"Tabela não permitida: '{table.sql(dialect='postgres')}'. "
                f"Use apenas tabelas do schema {ALLOWED_SCHEMA}, por exemplo {ALLOWED_SCHEMA}.vendas."
            )

        return tree.sql(dialect="postgres")

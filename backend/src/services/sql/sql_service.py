import logging
import time

from langchain_core.prompts import ChatPromptTemplate
from sqlalchemy.exc import DataError, ProgrammingError

from infra.database.sales_repository import SalesRepository
from services.sql.catalog import SCHEMA_CATALOG
from services.sql.config import SqlConfig
from services.sql.schemas import GeneratedQuery, SqlResult
from services.sql.sql_validator import SqlValidationError, SqlValidator

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Você escreve consultas PostgreSQL para a base de vendas de uma farmácia.
Regras:
- Gere uma única consulta SELECT (CTEs com WITH são permitidas), sempre com o schema, por exemplo vendas.vendas.
- Use apenas as tabelas e colunas do catálogo. Nunca altere dados.
- Os nomes de produto estão em inglês: traduza termos em português para o equivalente em inglês
  (por exemplo, paracetamol = acetaminophen) e busque com ILIKE '%termo%'.
- Use CURRENT_DATE para datas relativas, como hoje, mês passado ou este ano.
- Prefira agregações (SUM, COUNT, AVG) e use LIMIT em listagens e rankings.
- Se houver uma tentativa anterior com erro, corrija exatamente o erro apontado.

Catálogo:
{catalog}"""
HUMAN_PROMPT = """Pergunta: {question}
Instruções adicionais: {instructions}
Tentativa anterior: {feedback}"""


class SqlGenerationError(RuntimeError):
    pass


class SqlService():
    def __init__(self, config: SqlConfig, llm, repository: SalesRepository, validator: SqlValidator | None = None):
        self.config = config
        self.repository = repository
        self.validator = validator or SqlValidator()

        prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT),
            ("human", HUMAN_PROMPT),
        ])
        self.chain = prompt | llm.with_structured_output(GeneratedQuery)

    @classmethod
    def from_env(cls, llm) -> "SqlService":
        return cls(SqlConfig.from_env(), llm, SalesRepository.from_env())

    def query(self, question: str, instructions: str | None = None) -> SqlResult:
        if not question.strip():
            raise ValueError("A pergunta não pode ser vazia")

        started = time.perf_counter()
        attempts = self.config.max_corrections + 1
        feedback = "Nenhuma"

        for attempt in range(1, attempts + 1):
            sql = self._generate(question, instructions, feedback)
            try:
                result = self._execute(sql)
            except (SqlValidationError, ProgrammingError, DataError) as exc:
                error = self._describe(exc)
                logger.warning("Consulta rejeitada (tentativa %s/%s): %s | SQL: %s", attempt, attempts, error, sql)
                feedback = f"SQL: {sql}\nErro: {error}"
                continue

            logger.info(
                "Consulta concluída em %.2fs (tentativa %s/%s): %s linha(s)%s | SQL: %s",
                time.perf_counter() - started, attempt, attempts, len(result.rows),
                " (truncado)" if result.truncated else "", result.sql,
            )
            return result

        raise SqlGenerationError(f"Nenhuma consulta válida após {attempts} tentativa(s). Último erro: {error}")

    def _generate(self, question: str, instructions: str | None, feedback: str) -> str:
        generated = self.chain.invoke({
            "catalog": SCHEMA_CATALOG,
            "question": question,
            "instructions": instructions or "Nenhuma",
            "feedback": feedback,
        })
        logger.info("SQL gerado: %s", generated.sql)
        return generated.sql

    def _execute(self, sql: str) -> SqlResult:
        validated = self.validator.validate(sql)
        rows = self.repository.execute(validated, self.config.max_rows + 1)
        return SqlResult(sql=validated, rows=rows[:self.config.max_rows], truncated=len(rows) > self.config.max_rows)

    @staticmethod
    def _describe(exc: Exception) -> str:
        return str(getattr(exc, "orig", exc)).splitlines()[0]

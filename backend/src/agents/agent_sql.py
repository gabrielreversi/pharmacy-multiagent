import logging
from services.sql.sql_service import SqlService, SqlGenerationError
from services.response.sql_response_service import SqlResponseService

logger = logging.getLogger(__name__)


class SQLAgent:
    def __init__(self, sql_service: SqlService, response_service: SqlResponseService):
        self.sql_service = sql_service
        self.response_service = response_service

    def run(self, state):
        try:
            result = self.sql_service.query(state["input"], state.get("instructions"))
            content = self.response_service.get_answer(state["input"], result, state.get("instructions"))
        except SqlGenerationError as exc:
            logger.error("SQL sem consulta válida: %s", exc)
            content = "Não consegui montar uma consulta válida na base de vendas para essa pergunta."
        except Exception as exc:
            logger.exception("Falha no SQL")
            content = f"Base de vendas indisponível no momento ({type(exc).__name__}). Não foi possível consultar os dados."

        return {"agent_output": state.get("agent_output", []) + [{"agent": "sql", "content": content}]}

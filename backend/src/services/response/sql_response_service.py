import logging

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from services.sql.schemas import SqlResult

logger = logging.getLogger(__name__)

NO_DATA_ANSWER = "A consulta não retornou nenhum registro de vendas."
SYSTEM_PROMPT = """Você é um analista de dados de uma farmácia e responde perguntas sobre vendas.
Regras:
- Responda apenas com base no resultado da consulta fornecido. Nunca invente números.
- Valores monetários em reais (R$), no formato brasileiro, com duas casas decimais.
- Códigos de filial, vendedor e forma de pagamento devem ser citados como código, sem inventar significado.
- Se o resultado estiver truncado, avise que são apenas as primeiras linhas.
- Responda em português, de forma objetiva."""
HUMAN_PROMPT = """Pergunta: {question}
Instruções adicionais: {instructions}
Resultado ({total} linha(s){truncated}):
{table}"""


class SqlResponseService():
    def __init__(self, llm):
        prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT),
            ("human", HUMAN_PROMPT),
        ])
        self.chain = prompt | llm | StrOutputParser()

    def get_answer(self, question: str, result: SqlResult, instructions: str | None = None) -> str:
        if not result.rows:
            answer = NO_DATA_ANSWER
        else:
            answer = self.chain.invoke({
                "question": question,
                "instructions": instructions or "Nenhuma",
                "total": len(result.rows),
                "truncated": ", truncado" if result.truncated else "",
                "table": self._format_table(result),
            })
        logger.info("Resposta SQL gerada (%s caracteres)", len(answer))
        return f"{answer}\n\nConsulta utilizada:\n{result.sql}"

    @staticmethod
    def _format_table(result: SqlResult) -> str:
        columns = list(result.rows[0])
        lines = [" | ".join(columns)]
        lines.extend(" | ".join(str(row[column]) for column in columns) for row in result.rows)
        return "\n".join(lines)

from typing import Any

from pydantic import BaseModel, Field


class GeneratedQuery(BaseModel):
    sql: str = Field(description="Uma única consulta SELECT em PostgreSQL, usando o schema vendas")


class SqlResult(BaseModel):
    sql: str
    rows: list[dict[str, Any]] = Field(default_factory=list)
    truncated: bool = False

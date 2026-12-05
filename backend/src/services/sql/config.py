from dataclasses import dataclass

from core.env import optional


@dataclass(frozen=True)
class SqlConfig:
    max_rows: int
    max_corrections: int

    @classmethod
    def from_env(cls) -> "SqlConfig":
        return cls(
            max_rows=int(optional("SQL_MAX_ROWS", "100")),
            max_corrections=int(optional("SQL_MAX_CORRECTIONS", "2")),
        )

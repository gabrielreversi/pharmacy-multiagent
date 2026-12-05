from dataclasses import dataclass

from core.env import required


@dataclass(frozen=True)
class DatabaseConfig:
    url: str

    @classmethod
    def from_env(cls) -> "DatabaseConfig":
        return cls(url=required("DATABASE_URL"))


@dataclass(frozen=True)
class UserRoleDbConfig:
    url: str

    @classmethod
    def from_env(cls) -> "UserRoleDbConfig":
        return cls(url=required("USER_ROLE_DB_DATABASE_URL"))

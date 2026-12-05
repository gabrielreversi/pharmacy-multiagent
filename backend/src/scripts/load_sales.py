"""Carrega CSVs de vendas na tabela vendas.vendas.

Uso (a partir de backend/src, com as variaveis do .env exportadas):

    set -a; source ../../.env; set +a
    python -m scripts.load_sales ../../mock_data/MOCK_DATA.csv ../../mock_data/MOCK_DATA_2.csv

Regras:
- Todos os arquivos informados vao para a mesma tabela; o nome do arquivo fica em `source_file`.
- `sale_id` so e unico dentro de um arquivo, por isso a chave de negocio e (source_file, sale_id).
- Recarregar e seguro: as linhas de cada arquivo informado sao substituidas, as dos demais ficam.
- Se qualquer linha for invalida, nada e gravado. A carga de todos os arquivos e uma unica transacao.
"""
import argparse
import csv
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import psycopg.errors
from sqlalchemy import delete, func, insert, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import ProgrammingError

from infra.database.config import DatabaseConfig
from infra.database.models import Sale
from infra.database.session import create_db_engine

REQUIRED_COLUMNS = (
    "sale_id",
    "product_name",
    "price",
    "discount_percent",
    "quantity",
    "date",
    "manufacturer",
    "branch_code",
    "vendor_code",
    "payment_form",
)
DATE_FORMAT = "%m/%d/%Y"
INSERT_BATCH_SIZE = 500
MAX_ERRORS_SHOWN = 20
INT_MAX = 2_147_483_647


@dataclass
class ParseResult:
    rows: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    ignored_columns: list[str] = field(default_factory=list)


def parse_file(path: Path) -> ParseResult:
    result = ParseResult()
    seen_sale_ids: dict[int, int] = {}

    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        header = [name.strip() for name in (reader.fieldnames or [])]
        reader.fieldnames = header

        missing = [column for column in REQUIRED_COLUMNS if column not in header]
        if missing:
            result.errors.append(f"{path.name}: colunas ausentes: {', '.join(missing)}")
            return result
        result.ignored_columns = [column for column in header if column not in REQUIRED_COLUMNS]

        for raw in reader:
            line = reader.line_num
            try:
                row = _parse_row(raw)
            except ValueError as exc:
                result.errors.append(f"{path.name}:{line}: {exc}")
                continue

            first_line = seen_sale_ids.get(row["sale_id"])
            if first_line is not None:
                result.errors.append(
                    f"{path.name}:{line}: sale_id {row['sale_id']} repetido (primeira vez na linha {first_line})"
                )
                continue
            seen_sale_ids[row["sale_id"]] = line
            result.rows.append(row)

    if not result.rows and not result.errors:
        result.errors.append(f"{path.name}: arquivo sem linhas de dados")
    return result


def _parse_row(raw: dict) -> dict:
    if raw.get(None):
        raise ValueError("mais colunas do que o cabecalho")

    return {
        "sale_id": _integer(raw, "sale_id", minimum=1),
        "product_name": _text(raw, "product_name"),
        "price": _decimal(raw, "price", minimum=Decimal(0), max_integer_digits=8),
        "discount_percent": _decimal(
            raw, "discount_percent", minimum=Decimal(0), maximum=Decimal(100), max_integer_digits=3
        ),
        "quantity": _integer(raw, "quantity", minimum=1),
        "sale_date": _date(raw, "date"),
        "manufacturer": _text(raw, "manufacturer"),
        "branch_code": _integer(raw, "branch_code", minimum=0),
        "vendor_code": _integer(raw, "vendor_code", minimum=0),
        "payment_form": _integer(raw, "payment_form", minimum=0),
    }


def _value(raw: dict, column: str) -> str:
    value = (raw.get(column) or "").strip()
    if not value:
        raise ValueError(f"{column} vazio")
    return value


def _text(raw: dict, column: str) -> str:
    return _value(raw, column)


def _integer(raw: dict, column: str, minimum: int) -> int:
    value = _value(raw, column)
    try:
        number = int(value)
    except ValueError:
        raise ValueError(f"{column} invalido: {value!r} (esperado inteiro)") from None
    if number < minimum or number > INT_MAX:
        raise ValueError(f"{column} fora do intervalo: {number}")
    return number


def _decimal(
    raw: dict,
    column: str,
    minimum: Decimal,
    max_integer_digits: int,
    maximum: Decimal | None = None,
) -> Decimal:
    value = _value(raw, column)
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise ValueError(f"{column} invalido: {value!r} (esperado numero)") from None
    if not number.is_finite():
        raise ValueError(f"{column} invalido: {value!r}")
    if number < minimum or (maximum is not None and number > maximum):
        raise ValueError(f"{column} fora do intervalo: {value}")
    if number.as_tuple().exponent < -2:
        raise ValueError(f"{column} com mais de 2 casas decimais: {value}")
    if number >= Decimal(10) ** max_integer_digits:
        raise ValueError(f"{column} grande demais: {value}")
    return number


def _date(raw: dict, column: str) -> date:
    value = _value(raw, column)
    try:
        return datetime.strptime(value, DATE_FORMAT).date()
    except ValueError:
        raise ValueError(f"{column} invalida: {value!r} (esperado MM/DD/YYYY)") from None


def load(engine: Engine, files: dict[str, list[dict]]) -> dict[str, tuple[int, int]]:
    """Substitui, numa unica transacao, as linhas de cada arquivo. Retorna {arquivo: (removidas, inseridas)}."""
    summary: dict[str, tuple[int, int]] = {}
    with engine.begin() as connection:
        for source_file, rows in files.items():
            removed = connection.execute(delete(Sale).where(Sale.source_file == source_file)).rowcount
            for start in range(0, len(rows), INSERT_BATCH_SIZE):
                batch = [{**row, "source_file": source_file} for row in rows[start : start + INSERT_BATCH_SIZE]]
                connection.execute(insert(Sale), batch)
            summary[source_file] = (removed, len(rows))
    return summary


def count_rows(engine: Engine) -> int:
    with engine.connect() as connection:
        return connection.execute(select(func.count()).select_from(Sale)).scalar_one()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Carrega CSVs de vendas em vendas.vendas.")
    parser.add_argument("files", nargs="+", type=Path, help="um ou mais arquivos CSV de vendas")
    args = parser.parse_args(argv)

    names = [path.name for path in args.files]
    if len(set(names)) != len(names):
        print("Erro: dois arquivos com o mesmo nome; o nome e usado como source_file.", file=sys.stderr)
        return 2
    for path in args.files:
        if not path.is_file():
            print(f"Erro: arquivo nao encontrado: {path}", file=sys.stderr)
            return 2

    parsed: dict[str, list[dict]] = {}
    errors: list[str] = []
    for path in args.files:
        result = parse_file(path)
        errors.extend(result.errors)
        parsed[path.name] = result.rows
        if result.ignored_columns:
            print(f"Aviso: {path.name}: colunas ignoradas: {', '.join(result.ignored_columns)}")

    if errors:
        print(f"{len(errors)} erro(s) de validacao; nada foi gravado.", file=sys.stderr)
        for message in errors[:MAX_ERRORS_SHOWN]:
            print(f"  {message}", file=sys.stderr)
        if len(errors) > MAX_ERRORS_SHOWN:
            print(f"  ... e mais {len(errors) - MAX_ERRORS_SHOWN}", file=sys.stderr)
        return 1

    try:
        engine = create_db_engine(DatabaseConfig.from_env())
        summary = load(engine, parsed)
        total = count_rows(engine)
    except RuntimeError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    except ProgrammingError as exc:
        if isinstance(exc.orig, psycopg.errors.UndefinedTable):
            print("Erro: tabela vendas.vendas nao existe. Rode: alembic -c ../alembic.ini upgrade head", file=sys.stderr)
            return 2
        raise

    for source_file, (removed, inserted) in summary.items():
        print(f"{source_file}: {inserted} linhas inseridas ({removed} anteriores substituidas)")
    print(f"Total em vendas.vendas: {total} linhas")
    return 0


if __name__ == "__main__":
    sys.exit(main())

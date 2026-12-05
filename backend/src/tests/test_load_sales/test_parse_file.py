from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from scripts.load_sales import parse_file

HEADER = "sale_id,product_name,price,discount_percent,quantity,date,manufacturer,branch_code,vendor_code,payment_form"
MOCK_DATA_DIR = Path(__file__).resolve().parents[4] / "mock_data"


def write_csv(tmp_path: Path, *lines: str, name: str = "vendas.csv") -> Path:
    path = tmp_path / name
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_parses_valid_row_with_us_date_and_quoted_commas(tmp_path):
    path = write_csv(tmp_path, HEADER, '1,"Octisalate, Titanium Dioxide",164.32,9,8,10/12/2025,"Acme, Inc.",3,7,2')

    result = parse_file(path)

    assert result.errors == []
    assert result.rows == [
        {
            "sale_id": 1,
            "product_name": "Octisalate, Titanium Dioxide",
            "price": Decimal("164.32"),
            "discount_percent": Decimal("9"),
            "quantity": 8,
            "sale_date": date(2025, 10, 12),
            "manufacturer": "Acme, Inc.",
            "branch_code": 3,
            "vendor_code": 7,
            "payment_form": 2,
        }
    ]


def test_date_is_month_first(tmp_path):
    path = write_csv(tmp_path, HEADER, "1,Dipirona,10,5,1,2/3/2026,EMS,1,1,1")

    assert parse_file(path).rows[0]["sale_date"] == date(2026, 2, 3)


def test_missing_required_column_is_reported_and_nothing_is_parsed(tmp_path):
    path = write_csv(tmp_path, "sale_id,product_name,price", "1,Dipirona,10")

    result = parse_file(path)

    assert result.rows == []
    assert "colunas ausentes" in result.errors[0]
    assert "quantity" in result.errors[0]


def test_extra_columns_are_ignored_but_reported(tmp_path):
    path = write_csv(tmp_path, HEADER + ",valor_total", "1,Dipirona,10,5,1,2/3/2026,EMS,1,1,1,9.5")

    result = parse_file(path)

    assert result.errors == []
    assert result.ignored_columns == ["valor_total"]
    assert len(result.rows) == 1


@pytest.mark.parametrize(
    "row, expected",
    [
        ("1,Dipirona,10,5,1,13/25/2026,EMS,1,1,1", "date invalida"),
        ("1,Dipirona,abc,5,1,2/3/2026,EMS,1,1,1", "price invalido"),
        ("1,Dipirona,-1,5,1,2/3/2026,EMS,1,1,1", "price fora do intervalo"),
        ("1,Dipirona,10.999,5,1,2/3/2026,EMS,1,1,1", "mais de 2 casas decimais"),
        ("1,Dipirona,10,101,1,2/3/2026,EMS,1,1,1", "discount_percent fora do intervalo"),
        ("1,Dipirona,10,5,0,2/3/2026,EMS,1,1,1", "quantity fora do intervalo"),
        ("1,Dipirona,10,5,1.5,2/3/2026,EMS,1,1,1", "quantity invalido"),
        ("1,,10,5,1,2/3/2026,EMS,1,1,1", "product_name vazio"),
        ("1,Dipirona,10,5,1,2/3/2026,,1,1,1", "manufacturer vazio"),
        ("1,Dipirona,10,5,1,2/3/2026,EMS,1,1", "payment_form vazio"),
        ("1,Dipirona,10,5,1,2/3/2026,EMS,1,1,1,extra", "mais colunas"),
        ("1,Dipirona,NaN,5,1,2/3/2026,EMS,1,1,1", "price"),
    ],
)
def test_invalid_row_reports_file_line_and_reason(tmp_path, row, expected):
    path = write_csv(tmp_path, HEADER, row)

    result = parse_file(path)

    assert result.rows == []
    assert len(result.errors) == 1
    assert result.errors[0].startswith("vendas.csv:2:")
    assert expected in result.errors[0]


def test_duplicate_sale_id_inside_one_file_is_rejected(tmp_path):
    path = write_csv(
        tmp_path,
        HEADER,
        "1,Dipirona,10,5,1,2/3/2026,EMS,1,1,1",
        "1,Paracetamol,12,5,2,2/4/2026,EMS,1,1,1",
    )

    result = parse_file(path)

    assert len(result.rows) == 1
    assert "sale_id 1 repetido" in result.errors[0]
    assert result.errors[0].startswith("vendas.csv:3:")


def test_header_only_file_is_an_error(tmp_path):
    path = write_csv(tmp_path, HEADER)

    assert "sem linhas" in parse_file(path).errors[0]


def test_utf8_bom_is_accepted(tmp_path):
    path = tmp_path / "bom.csv"
    path.write_bytes(("\ufeff" + HEADER + "\n1,Dipirona,10,5,1,2/3/2026,EMS,1,1,1\n").encode("utf-8"))

    result = parse_file(path)

    assert result.errors == []
    assert len(result.rows) == 1


@pytest.mark.skipif(not (MOCK_DATA_DIR / "MOCK_DATA.csv").exists(), reason="mock_data nao encontrado")
@pytest.mark.parametrize("name", ["MOCK_DATA.csv", "MOCK_DATA_2.csv"])
def test_real_mock_files_are_valid(name):
    result = parse_file(MOCK_DATA_DIR / name)

    assert result.errors == []
    assert len(result.rows) == 1000

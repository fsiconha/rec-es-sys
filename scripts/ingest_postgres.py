from __future__ import annotations

import argparse
import os
import csv
from datetime import date
from pathlib import Path
from typing import Iterable

from psycopg2 import connect, sql
from psycopg2.extras import execute_batch
from yaml import safe_load

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = PROJECT_ROOT / "scripts" / "ingest_config.yaml"
DEFAULT_DSN = "postgresql://recsys:recsys@localhost:5432/recsys"

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Carrega os datasets ficticios do diretório data/ para Postgres usando CSV."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG,
        help="Caminho do YAML com dsn e lista de datasets.",
    )
    parser.add_argument(
        "--truncate",
        action="store_true",
        help="Trunca as tabelas antes de inserir (sobrepoe valor do config).",
    )
    return parser.parse_args()


def load_config(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Config nao encontrada: {path}")
    with path.open("r", encoding="utf-8") as f:
        return safe_load(f) or {}


def resolve_path(relative: str | Path) -> Path:
    candidate = Path(relative)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


def ensure_table(conn, dataset_name: str, definition: dict) -> str:
    columns_def = definition.get("columns") or []
    if not columns_def:
        raise ValueError(f"Dataset {dataset_name} sem colunas definidas no YAML.")

    table_name = definition.get("table") or dataset_name
    cols_sql: list[str] = []
    for col in columns_def:
        col_name = col["name"]
        pg_type = col["type"]
        required = bool(col.get("required", False))
        suffix = " NOT NULL" if required else ""
        cols_sql.append(f'"{col_name}" {pg_type}{suffix}')

    create_stmt = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(cols_sql)})'
    with conn.cursor() as cur:
        cur.execute(create_stmt)
    return table_name


def normalize_row(dataset_name: str, columns_def: list[dict], row: dict) -> list:
    values: list = []
    for col in columns_def:
        col_name = col["name"]
        col_type = col["type"]
        required = bool(col.get("required", False))
        value = row.get(col_name)
        if value is None and required:
            raise ValueError(f"Campo obrigatorio ausente: {col_name} em {dataset_name}")
        if value is not None:
            value = cast_value(col_type, value)
        values.append(value)
    return values


def insert_rows(
    conn, dataset_name: str, definition: dict, rows: list[dict], truncate: bool
) -> int:
    columns_def = definition.get("columns") or []
    if not columns_def:
        raise ValueError(f"Dataset {dataset_name} sem colunas definidas no YAML.")

    table = definition.get("table") or dataset_name
    columns = [col["name"] for col in columns_def]

    with conn.cursor() as cur:
        if truncate:
            cur.execute(sql.SQL("TRUNCATE TABLE {table}").format(table=sql.Identifier(table)))

        placeholders = sql.SQL(", ").join(sql.Placeholder() * len(columns))
        insert_stmt = sql.SQL("INSERT INTO {table} ({cols}) VALUES ({values})").format(
            table=sql.Identifier(table),
            cols=sql.SQL(", ").join(sql.Identifier(c) for c in columns),
            values=placeholders,
        )

        rows_values: Iterable[list] = (
            normalize_row(dataset_name, columns_def, row) for row in rows
        )
        execute_batch(cur, insert_stmt, rows_values, page_size=500)
    return len(rows)


def load_csv_rows(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return [dict(r) for r in reader]


def cast_value(col_type: str, value: str):
    text = str(value).strip()
    if text == "":
        return None
    if col_type.startswith("INTEGER"):
        return int(text)
    if col_type.startswith("NUMERIC") or col_type.startswith("REAL"):
        return float(text)
    if col_type == "DATE":
        return date.fromisoformat(text)
    return text


def main() -> None:
    args = parse_args()
    config = load_config(args.config)

    dsn = os.getenv("POSTGRES_DSN") or config.get("postgres_dsn") or DEFAULT_DSN
    truncate = args.truncate or bool(config.get("truncate"))

    datasets = config.get("datasets") or []
    if not datasets:
        raise SystemExit("Nenhum dataset configurado no YAML.")

    with connect(dsn) as conn:
        for ds in datasets:
            name = ds.get("name")
            if not name:
                print("[AVISO] Item de dataset sem 'name' ignorado.")
                continue

            path = resolve_path(ds.get("file", ""))
            if not path.exists():
                print(f"[AVISO] Arquivo nao encontrado: {path}")
                continue

            records = load_csv_rows(path)
            table_name = ensure_table(conn, name, ds)
            inserted = insert_rows(conn, name, ds, records, truncate=truncate)
            conn.commit()
            print(f"[OK] {inserted} registros inseridos em {table_name} ({path})")


if __name__ == "__main__":
    main()

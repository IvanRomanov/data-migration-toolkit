"""Input normalization, validation and idempotent SQLite loading."""

from __future__ import annotations

import csv
import json
import sqlite3
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class MigrationResult:
    loaded: int
    rejected: int
    duplicates_in_file: int
    errors: tuple[str, ...]


def read_records(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as file:
            return list(csv.DictReader(file))
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError("JSON input must be an array of objects")
        return data
    if suffix == ".xml":
        root = ET.parse(path).getroot()
        return [{child.tag: child.text for child in record} for record in root.findall("record")]
    raise ValueError(f"Unsupported input format: {suffix}")


def normalize_record(record: dict[str, Any]) -> dict[str, Any]:
    external_id = str(record.get("external_id", "")).strip()
    name = str(record.get("name", "")).strip()
    updated_at = str(record.get("updated_at", "")).strip()
    try:
        amount = float(record.get("amount"))
    except (TypeError, ValueError) as exc:
        raise ValueError("amount must be numeric") from exc
    if not external_id:
        raise ValueError("external_id is required")
    if not name:
        raise ValueError("name is required")
    if not updated_at:
        raise ValueError("updated_at is required")
    return {
        "external_id": external_id,
        "name": name,
        "amount": amount,
        "updated_at": updated_at,
    }


def initialize_database(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS records (
                external_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                amount REAL NOT NULL,
                updated_at TEXT NOT NULL
            )"""
        )


def migrate(records: Iterable[dict[str, Any]], db_path: Path) -> MigrationResult:
    initialize_database(db_path)
    errors: list[str] = []
    accepted: dict[str, dict[str, Any]] = {}
    rejected = 0
    duplicate_count = 0

    for index, raw in enumerate(records, start=1):
        try:
            item = normalize_record(raw)
        except (ValueError, AttributeError) as exc:
            rejected += 1
            errors.append(f"row {index}: {exc}")
            continue
        if item["external_id"] in accepted:
            duplicate_count += 1
        accepted[item["external_id"]] = item

    with sqlite3.connect(db_path) as connection:
        connection.executemany(
            """INSERT INTO records(external_id, name, amount, updated_at)
               VALUES (:external_id, :name, :amount, :updated_at)
               ON CONFLICT(external_id) DO UPDATE SET
                 name=excluded.name,
                 amount=excluded.amount,
                 updated_at=excluded.updated_at""",
            list(accepted.values()),
        )

    return MigrationResult(
        loaded=len(accepted),
        rejected=rejected,
        duplicates_in_file=duplicate_count,
        errors=tuple(errors),
    )


def migrate_to_postgres(records: Iterable[dict[str, Any]], database_url: str) -> MigrationResult:
    """Load normalized rows into PostgreSQL using psycopg 3 (optional dependency)."""
    try:
        import psycopg  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("Install the optional PostgreSQL dependency: pip install '.[postgres]'") from exc

    errors: list[str] = []
    accepted: dict[str, dict[str, Any]] = {}
    rejected = 0
    duplicate_count = 0
    for index, raw in enumerate(records, start=1):
        try:
            item = normalize_record(raw)
        except (ValueError, AttributeError) as exc:
            rejected += 1
            errors.append(f"row {index}: {exc}")
            continue
        if item["external_id"] in accepted:
            duplicate_count += 1
        accepted[item["external_id"]] = item

    with psycopg.connect(database_url) as connection:
        connection.execute("""CREATE TABLE IF NOT EXISTS records (
            external_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            amount NUMERIC(18, 4) NOT NULL,
            updated_at TEXT NOT NULL
        )""")
        if accepted:
            connection.executemany(
                """INSERT INTO records(external_id, name, amount, updated_at)
                   VALUES (%s, %s, %s, %s)
                   ON CONFLICT (external_id) DO UPDATE SET
                     name = EXCLUDED.name,
                     amount = EXCLUDED.amount,
                     updated_at = EXCLUDED.updated_at""",
                [
                    (row["external_id"], row["name"], row["amount"], row["updated_at"])
                    for row in accepted.values()
                ],
            )

    return MigrationResult(
        loaded=len(accepted),
        rejected=rejected,
        duplicates_in_file=duplicate_count,
        errors=tuple(errors),
    )

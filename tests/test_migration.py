import json
import sqlite3

from migration_toolkit.core import migrate, read_records


def test_json_migration_upserts_and_deduplicates(tmp_path):
    source = tmp_path / "records.json"
    source.write_text(json.dumps([
        {"external_id": "1", "name": "Old", "amount": "10", "updated_at": "2026-01-01"},
        {"external_id": "1", "name": "New", "amount": "12", "updated_at": "2026-01-02"},
        {"external_id": "2", "name": "Bad", "amount": "not-a-number", "updated_at": "2026-01-02"},
    ]), encoding="utf-8")
    db = tmp_path / "target.db"

    result = migrate(read_records(source), db)
    assert result.loaded == 1
    assert result.rejected == 1
    assert result.duplicates_in_file == 1

    with sqlite3.connect(db) as connection:
        row = connection.execute("SELECT name, amount FROM records WHERE external_id='1'").fetchone()
    assert row == ("New", 12.0)


def test_repeat_run_is_safe(tmp_path):
    db = tmp_path / "target.db"
    records = [{"external_id": "A", "name": "Item", "amount": 5, "updated_at": "today"}]
    migrate(records, db)
    migrate(records, db)
    with sqlite3.connect(db) as connection:
        count = connection.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    assert count == 1

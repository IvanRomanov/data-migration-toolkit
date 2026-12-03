from __future__ import annotations

import argparse
import json
from pathlib import Path

from migration_toolkit.core import migrate, migrate_to_postgres, read_records


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate CSV, JSON or XML records into SQLite")
    parser.add_argument("--input", required=True, type=Path, help="Input file path")
    parser.add_argument("--db", type=Path, help="Target SQLite database path")
    parser.add_argument("--database-url", help="Optional PostgreSQL connection URL (requires psycopg)")
    args = parser.parse_args()
    if bool(args.db) == bool(args.database_url):
        parser.error("provide exactly one of --db or --database-url")

    records = read_records(args.input)
    result = migrate_to_postgres(records, args.database_url) if args.database_url else migrate(records, args.db)
    print(json.dumps({
        "loaded": result.loaded,
        "rejected": result.rejected,
        "duplicates_in_file": result.duplicates_in_file,
        "errors": result.errors,
    }, indent=2))
    return 0 if result.rejected == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())

<img width="1400" height="933" alt="screenshot" src="https://github.com/user-attachments/assets/99c1a4ca-c92c-431e-a973-b3eac88692cf" />

# Data Migration Toolkit

A small, repeatable ETL utility that reads CSV, JSON, or XML records, normalizes and validates them, then upserts them into SQLite using a stable external ID.

## Features

- CSV, JSON, and simple XML input adapters
- Canonical field mapping: `external_id`, `name`, `amount`, `updated_at`
- Required-field and numeric validation
- Duplicate handling within a source file
- Idempotent database upsert using a primary key
- Summary of loaded, rejected, and duplicate records
- Unit tests for ingestion and repeat runs

## Input examples

CSV header: `external_id,name,amount,updated_at`

JSON: an array of objects with those keys.

XML: `<records><record><external_id>...</external_id><name>...</name><amount>...</amount><updated_at>...</updated_at></record></records>`.

## Run

```bash
python -m venv .venv
pip install -r requirements.txt
python -m migration_toolkit.cli --input examples/products.json --db ./data/target.db
```

The `src` layout requires installing the project first:

```bash
pip install -e .
```

An optional PostgreSQL repository is included. Install its driver and pass a connection URL:

```bash
pip install -e ".[postgres]"
python -m migration_toolkit.cli --input examples/products.json --database-url "postgresql://user:password@localhost:5432/portfolio"
```

The SQLite mode is self-contained for reviewers; the PostgreSQL mode demonstrates a parameterized upsert using `psycopg` 3. The PostgreSQL path requires a running database and is not exercised by the SQLite unit tests.

## Tests

```bash
pytest -q
```

## Production considerations

For a real migration, add explicit source/target schema discovery, foreign-key dependency ordering, batch checkpoints, transaction boundaries, audit tables, data reconciliation, rollback strategy, and masked exception samples. Never run a first migration against production without a backup and a tested restore procedure.

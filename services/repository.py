"""SQLite-backed repository. CSV seed files are loaded into SQLite on start-up."""
from __future__ import annotations

import csv
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional

SEED_DIR = Path(__file__).resolve().parents[1] / "data"
TABLES = ["sources", "drugs", "entities", "relations", "interactions"]


def split(value: Optional[str]) -> List[str]:
    return [v.strip() for v in (value or "").split(";") if v.strip()]


class Repository:
    def __init__(self, seed_dir: Path = SEED_DIR, db_path: Optional[str] = None):
        self.seed_dir = Path(seed_dir)
        self.conn = sqlite3.connect(db_path or ":memory:", check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        for table in TABLES:
            self._load_table(table)

    def _load_table(self, table: str) -> None:
        with open(self.seed_dir / f"{table}.csv", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            cols = reader.fieldnames or []
            rows = list(reader)
        self.conn.execute(f"DROP TABLE IF EXISTS {table}")
        self.conn.execute(f"CREATE TABLE {table} ({', '.join(c + ' TEXT' for c in cols)})")
        self.conn.executemany(
            f"INSERT INTO {table} VALUES ({', '.join('?' for _ in cols)})",
            [[r[c] for c in cols] for r in rows],
        )
        self.conn.commit()

    def query(self, sql: str, params: tuple = ()) -> List[Dict]:
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    # ---- typed accessors
    def sources(self) -> List[Dict]:
        return self.query("SELECT * FROM sources ORDER BY source_id")

    def source(self, source_id: str) -> Optional[Dict]:
        rows = self.query("SELECT * FROM sources WHERE source_id = ?", (source_id,))
        return rows[0] if rows else None

    def drugs(self) -> List[Dict]:
        return self.query("SELECT * FROM drugs ORDER BY generic_name")

    def entities(self) -> List[Dict]:
        return self.query("SELECT * FROM entities")

    def relations(self) -> List[Dict]:
        return self.query("SELECT * FROM relations")

    def interactions(self) -> List[Dict]:
        return self.query("SELECT * FROM interactions ORDER BY interaction_id")

    def search_drugs(self, text: str, limit: int = 20) -> List[Dict]:
        like = f"%{text.strip().lower()}%"
        return self.query(
            "SELECT * FROM drugs WHERE lower(generic_name) LIKE ? OR lower(brand_names) LIKE ? "
            "OR lower(active_ingredient) LIKE ? ORDER BY generic_name LIMIT ?",
            (like, like, like, limit),
        )

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pymongo import MongoClient


def _load(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    if not isinstance(data, list):
        raise ValueError(f"{path} must contain a JSON array")
    return data


def main() -> None:
    """Import exported collection JSON files into MongoDB."""
    source_dir = Path(os.getenv("MIGRATION_JSON_DIR", "migration_export"))
    client = MongoClient(os.getenv("MONGODB_URI", "mongodb://localhost:27017"))
    db = client[os.getenv("MONGODB_DB", "mediflow")]

    for collection in [
        "users",
        "patients",
        "appointments",
        "doctors",
        "calendar_blocks",
        "calendar_events",
    ]:
        docs = _load(source_dir / f"{collection}.json")
        if not docs:
            continue
        db[collection].insert_many(docs, ordered=False)
        print(f"Imported {len(docs)} documents into {collection}")


if __name__ == "__main__":
    main()

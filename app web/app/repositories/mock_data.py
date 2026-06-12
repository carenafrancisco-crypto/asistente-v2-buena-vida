import json
from functools import lru_cache
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@lru_cache
def load_catalog() -> list[dict]:
    return _load_json("catalog.json")


@lru_cache
def load_sync_runs() -> list[dict]:
    return _load_json("sync_runs.json")


def _load_json(filename: str) -> list[dict]:
    path = DATA_DIR / filename
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)

import json
from functools import lru_cache
from pathlib import Path

from app.schemas import Scheme


DATA_FILE = Path(__file__).resolve().parents[3] / "data" / "schemes.json"


@lru_cache(maxsize=1)
def load_schemes() -> list[Scheme]:
    with DATA_FILE.open("r", encoding="utf-8") as file:
        raw_schemes = json.load(file)
    return [Scheme.model_validate(item) for item in raw_schemes]


def get_scheme_map() -> dict[str, Scheme]:
    return {scheme.scheme_id: scheme for scheme in load_schemes()}
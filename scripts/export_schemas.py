"""Export every shared Pydantic contract as JSON Schema."""

import inspect
import json
import sys
from pathlib import Path

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from libs.schemas import models  # noqa: E402

OUTPUT = ROOT / "schemas"
OUTPUT.mkdir(exist_ok=True)
for name, value in inspect.getmembers(models, inspect.isclass):
    if value.__module__ == models.__name__ and issubclass(value, BaseModel):
        (OUTPUT / f"{name}.schema.json").write_text(
            json.dumps(value.model_json_schema(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
print(f"Exported {len(list(OUTPUT.glob('*.schema.json')))} schemas to {OUTPUT}")

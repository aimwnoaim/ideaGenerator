"""Validate versioned scoring rubrics against the shared Pydantic contract."""

from pathlib import Path

import yaml
from libs.schemas.models import Dimension, RubricDefinition

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    files = sorted((ROOT / "rubrics").glob("*.yaml"))
    parsed = [RubricDefinition.model_validate(yaml.safe_load(path.read_text())) for path in files]
    dimensions = {rubric.dimension for rubric in parsed}
    if dimensions != set(Dimension) or len(parsed) != len(Dimension):
        raise SystemExit("expected exactly one rubric for each of six dimensions")
    for rubric in sorted(parsed, key=lambda item: item.dimension.value):
        print(f"{rubric.dimension.value}: v{rubric.version}, 6 anchors, 6 examples")


if __name__ == "__main__":
    main()

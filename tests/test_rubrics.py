from pathlib import Path

import yaml
from libs.schemas.models import Dimension, RubricDefinition

ROOT = Path(__file__).resolve().parents[1]


def test_all_dimension_rubrics_have_six_validated_anchors_and_examples():
    files = sorted((ROOT / "rubrics").glob("*.yaml"))
    rubrics = [RubricDefinition.model_validate(yaml.safe_load(path.read_text())) for path in files]
    assert {rubric.dimension for rubric in rubrics} == set(Dimension)
    assert len(rubrics) == 6
    assert all(rubric.version == 2 and len(rubric.examples) == 6 for rubric in rubrics)


def test_rubric_registry_command_succeeds():
    from scripts.validate_rubrics import main

    main()

#!/usr/bin/env sh
set -eu
python -m pytest tests/test_verdict_engine.py tests/behavior tests/test_scouts.py -q
python -m jobs.evaluation.run "$@"

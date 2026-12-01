#!/usr/bin/env sh
set -eu
python -m pytest tests/test_verdict_engine.py tests/behavior -q
printf 'Placeholder evaluation checks passed; full labelled-set evaluation is a later phase.\n'

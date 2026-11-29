"""Render SHA-tagged Kustomize resources into a temporary deployment directory."""

import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "k8s" / "base"
TARGET = ROOT / ".tmp" / "k8s"
tag = (
    os.getenv("IMAGE_TAG")
    or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
)
if not re.fullmatch(r"[0-9a-f]{7,40}", tag):
    raise SystemExit("IMAGE_TAG must be a commit SHA (7-40 lowercase hex characters)")
if TARGET.exists():
    shutil.rmtree(TARGET)
shutil.copytree(BASE, TARGET)
shutil.copytree(ROOT / "k8s" / "jobs", TARGET / "jobs")
for path in TARGET.rglob("*.yaml"):
    path.write_text(
        path.read_text(encoding="utf-8").replace("__IMAGE_TAG__", tag), encoding="utf-8"
    )
print(f"Rendered {TARGET.relative_to(ROOT)} with image tag {tag}")

# Use the Python Trixie base image

**Status:** Accepted
**Context:** The first Trivy image scan found critical SQLite and zlib findings in the Debian Bookworm base layer.
**Options:** (1) continue using Bookworm and accept critical findings, (2) add ad hoc package upgrades to Bookworm, (3) use the official pinned Python slim image based on Debian Trixie.
**Decision:** Pin Python services to `python:3.12.16-slim-trixie`.
**Why:** Debian's tracker lists the identified SQLite and zlib vulnerabilities as fixed in Trixie, and the official Python image publishes the requested versioned tag.
**Cost:** Base-image changes require rebuilding and scanning all service images.
**AI use:** Selected after reviewing Trivy output and authoritative Docker and Debian security references; the PR scan must verify the result.

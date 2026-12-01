# Pin the fixed Brotli package in the UI image

**Status:** Accepted
**Context:** Trivy identified a critical Brotli decoder finding in the NGINX Alpine runtime image.
**Options:** (1) keep the affected package, (2) upgrade every Alpine package without pinning, (3) pin the fixed `brotli-libs` version from the same Alpine branch.
**Decision:** Install `brotli-libs=1.2.1-r0` from Alpine v3.24 when building the UI runtime.
**Why:** The Alpine package index publishes this fixed version for v3.24; pinning makes the security update explicit while preserving the NGINX image tag.
**Cost:** Recheck the exact package version when updating the base image.
**AI use:** Selected after inspecting the Trivy finding and Alpine's official package index; require a successful image scan.

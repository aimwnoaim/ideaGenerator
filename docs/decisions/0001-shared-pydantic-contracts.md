# Use Pydantic as the single contract source

**Status:** Accepted  
**Context:** Guide Section 2 requires every module to validate exchanged JSON and keep schemas in the repository.  
**Options:** (1) hand-maintained JSON Schema, (2) duplicated per-service models, (3) shared Pydantic models with exported JSON Schema.  
**Decision:** Keep canonical models in `libs/schemas`, validate FastAPI inputs and outputs with them, and export schemas to `schemas/`.  
**Why:** One field definition drives runtime validation and contract review.  
**Cost:** Services share a small Python package and must coordinate version changes.  
**AI use:** Drafted with Codex; check against both project PDFs and tests.

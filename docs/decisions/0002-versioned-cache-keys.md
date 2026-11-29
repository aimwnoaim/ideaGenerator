# Include input versions in cache keys

**Status:** Accepted  
**Context:** A profile or rubric update must not reuse a stale retrieval or verdict result.  
**Options:** (1) time-only expiry, (2) delete keys on updates, (3) include profile, rubric and engine versions in keys.  
**Decision:** Use the three versions in every `VersionedCache` key and retain a finite TTL.  
**Why:** New versions naturally select new cache entries; a regression test proves the profile version changes the key.  
**Cost:** Old entries remain until TTL expiry.  
**AI use:** Drafted with Codex; key composition and tests reviewed in code.

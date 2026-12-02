# ADR-0002: Country-filtered BM25 retrieval over policy sections, with mandatory citations

- Status: Accepted (2026-12-02)

## Context
There are 12 policy documents (about 77 KB). The answer must be right for the employee's country (US: 15 days PTO, IN: 18 days, DE: 30 days) and must cite the document and section. Hosted embeddings are optional and add a dependency and a data flow.

## Decision
- At startup, parse the markdown files and the PDFs (pypdf) into **sections** (`§3.1 Annual entitlement`), each tagged with a country (`US`, `IN`, `DE` or `GLOBAL`) and a document title.
- Search only the employee's country plus `GLOBAL` sections. Use BM25 with a small synonym map (PTO ↔ annual leave ↔ earned leave ↔ Urlaub; parental ↔ maternity ↔ Elternzeit) and take the top 6 sections.
- The LLM answers only from those sections and must end with `Source: <Document>, §<section>`. Code checks that the cited section is one of the sections it was given. If it isn't, or if the model returns `NO_ANSWER`, the reply becomes a fixed refusal that refers the employee to HR.
- **The 2023 Leave Policy Overview is excluded** from the index (`config/app.yaml: excluded_documents`). It contradicts the 2026 country policies (20 days for everyone), so including it would produce wrong answers (assumption A-1).
- No embeddings in v1. The embedding env vars are read but unused, which the contract allows.

## Consequences
+ Cheap (about 2–4k input tokens), deterministic and testable offline.
+ Answers for another country can't leak in, because retrieval never returns them.
− Questions phrased very differently from the policy wording may retrieve poorly. Mitigated by the synonym map and by tracking misses in evals. Embeddings can be added later behind the same interface.

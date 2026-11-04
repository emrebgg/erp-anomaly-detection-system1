# Graph Report - procurement-topic-audit  (2026-11-02)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 227 nodes · 542 edges · 10 communities
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 21 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `f6c254a2`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- imports.py
- model_browser.py
- service.py
- engine.py
- corpus.py
- examples.py
- analyze
- explanation.py
- line_matching.py
- study.py

## God Nodes (most connected - your core abstractions)
1. `Corpus` - 23 edges
2. `analyze()` - 21 edges
3. `ReviewRequest` - 18 edges
4. `Record` - 10 edges
5. `preview()` - 10 edges
6. `applicability()` - 10 edges
7. `browse()` - 9 edges
8. `review()` - 9 edges
9. `ImportErrorDetail` - 8 edges
10. `CorpusError` - 8 edges

## Surprising Connections (you probably didn't know these)
- `ReviewRequest` --uses--> `InvoiceLine`  [INFERRED]
  schemas.py → line_schemas.py
- `ReviewRequest` --uses--> `OrderLine`  [INFERRED]
  schemas.py → line_schemas.py
- `ReviewRequest` --uses--> `ReceiptLine`  [INFERRED]
  schemas.py → line_schemas.py
- `model_transfer()` --uses--> `ModelCase`  [INFERRED]
  service.py → schemas.py
- `model_cases()` --uses--> `InvalidModelFilter`  [INFERRED]
  service.py → model_browser.py

## Import Cycles
- None detected.

## Communities (10 total, 0 thin omitted)

### Community 0 - "imports.py"
Cohesion: 0.09
Nodes (35): defusedxml, checked_value(), ImportErrorDetail, issue(), linkage_warnings(), parse_excel(), preview(), ValueError (+27 more)

### Community 1 - "model_browser.py"
Cohesion: 0.11
Nodes (28): Content identity for the implementation that produced an analysis., catalog(), Read-only data inventory. Public purchasing events never become Turkish-law…, _stat(), _verify_bpi(), functools, hashlib, json (+20 more)

### Community 2 - "service.py"
Cohesion: 0.13
Nodes (28): datetime, fastapi, fastapi_responses, get, math, attach(), load_packet(), packet_dates() (+20 more)

### Community 3 - "engine.py"
Cohesion: 0.15
Nodes (23): add(), Deterministic review signals; no statistical-model or legal-verdict promotion., connection_for(), Reviewed rule-to-fact explanations; these do not determine a legal violation., check_limit(), Compare only the explicitly documented standard monetary branch of 22/d., Never combine across period, beneficiary class, currency or unverified basis., split_pattern() (+15 more)

### Community 4 - "corpus.py"
Cohesion: 0.13
Nodes (14): Corpus, CorpusError, docx_paragraphs(), plain(), ValueError, Offline, byte-pinned official evidence and date-specific provision resolution.…, sha(), Text (+6 more)

### Community 5 - "examples.py"
Cohesion: 0.22
Nodes (11): copy, catalog(), Controlled, fictional teaching pairs. Never a held-out performance benchmark., examples(), Small, visibly synthetic cases. No patient or actual supplier data., hospital_examples(), Small fictional procurement examples, without patients or clinical decisions., Procurement evidence and legal-reference review, independent of ML benchmarks. (+3 more)

### Community 6 - "analyze"
Cohesion: 0.24
Nodes (11): engine_fingerprint(), analyze(), expert_packet(), fingerprint(), Fixed developer regression evaluation. Expected answers never enter review/LLM…, read_set(), run_evaluation(), sha() (+3 more)

### Community 7 - "explanation.py"
Cohesion: 0.17
Nodes (13): Claim, Draft, explain(), generation_schema(), payload_for(), BaseModel, Local, optional LLM drafts. Structured citation checks are not legal validation., Constrain copied references per finding, then independently validate them. (+5 more)

### Community 8 - "line_matching.py"
Cohesion: 0.31
Nodes (10): collections, affects(), header_affects(), is_credit(), plan_credits(), Explicit quantity-credit links. A credit never implies returned goods or cash., decimal, control_titles() (+2 more)

### Community 9 - "study.py"
Cohesion: 0.39
Nodes (6): Reviewed artifact pins; excluded from the code fingerprint to avoid self-…, Read-only, fail-closed publication of separately pinned synthetic experiments., sha(), study_fingerprint(), summary(), verified_bundle()

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Corpus` connect `corpus.py` to `study.py`, `service.py`, `engine.py`, `analyze`?**
  _High betweenness centrality (0.082) - this node is a cross-community bridge._
- **Why does `ReviewRequest` connect `analyze` to `imports.py`, `service.py`, `engine.py`, `examples.py`?**
  _High betweenness centrality (0.071) - this node is a cross-community bridge._
- **Why does `analyze()` connect `analyze` to `line_matching.py`, `service.py`, `engine.py`, `corpus.py`?**
  _High betweenness centrality (0.069) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `Corpus` (e.g. with `source_catalog()` and `workspace_overview()`) actually correct?**
  _`Corpus` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Are the 10 inferred relationships involving `ReviewRequest` (e.g. with `catalog()` and `analyze()`) actually correct?**
  _`ReviewRequest` has 10 INFERRED edges - model-reasoned connections that need verification._
- **Should `imports.py` be split into smaller, more focused modules?**
  _Cohesion score 0.08943089430894309 - nodes in this community are weakly interconnected._
- **Should `model_browser.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10887096774193548 - nodes in this community are weakly interconnected._

## Naming and audit limit
Community labels were assigned from source symbols by the parent coding agent. The optional CLI labeler failed; it produced no semantic model result. Code-only extraction excludes legal documents and does not establish legal validity. No paid fallback was used.

# Project 018 — Searchable Document API

**Local application verification: PASS. Publication and shared integration: pending verification.**
Personal documentation review, walkthrough and independent practice remain pending.

## Implemented endpoints and behavior

- GET /health, generated /openapi.json and local /docs.
- POST /documents and GET/PATCH/DELETE /documents/{id} with bounded title/body, normalized tags and UTC timestamps; normalized no-op patches preserve updated_at.
- GET /search accepts 1–10 bounded alphanumeric keywords joined as trusted quoted AND terms, with an optional normalized tag and bounded pagination.
- unicode61 remove_diacritics 2 tokenization; weighted BM25 title 5/body 1, lower scores first and ascending ID ties.
- Hits contain ID, title, score and a whitespace-normalized plain-text excerpt capped at 240 characters; CRUD and index changes commit atomically.

## Database, architecture and safety

FastAPI/Pydantic contracts call a document service with parameterized SQL and an injected UTC clock. External-content FTS5 indexes title/body, maintained by three triggers in the same transaction as CRUD. Runtime capability and owned-schema checks include expected FTS shadow structures; bounded keyword grammar and sanitized HTTP errors protect the local interface.

- Probe real FTS5 capability and validate application schema plus known shadow structures before use.
- Accept only bounded alphanumeric keywords, quote them individually and join fixed AND expressions; reserve phrase grammar for learning.
- Use title/body weights 5/1 with ascending BM25 and ID ties, normalized tag filtering and capped plain excerpts.
- Keep the launcher on 127.0.0.1, require exclusive owned database initialization, enforce both 8,000-character body and 16 KiB request limits, and use synthetic text only.

## Actual quality evidence

| Check | Actual result |
|---|---|
| Ruff lint / formatting | Passed |
| Automated pytest tests | 57 passed |
| Statement coverage | 453/511 = 88.65% |
| Branch coverage | 84/114 = 73.68% |
| Combined coverage | 85.92% |
| Dependency consistency | No broken requirements |
| Vulnerability audit | Zero known findings across 53 pinned dependencies |
| Source distribution / wheel | Built successfully |
| Clean installed wheel | Passed outside the source checkout; isolated import and both entry points |
| Installed loopback HTTP smoke | Passed with actual local servers |

The project Python3.12 runtime reports SQLite3.46.0; an actual in-memory FTS5 probe with unicode61 remove_diacritics2 matched cafe to Café. Tests cover native trigger-driven indexing, title-weighted ranking and exact-score ID ties, safe AND keywords/literal operator words, malformed-query rejection, tag pagination, bounded plain-text excerpts, no-op UTC timestamps, and rollback of document/index/tag creation, updates and deletion. Full QA and installed wheel were rerun after the final startup capability-probe ordering refinement.


Actual clean installed-wheel HTTP demo verified document creation and normalized tags, case-insensitive multiword keyword search with a tag filter, cafe matching Café, transactional index changes after editing, no-op timestamp preservation, removal of deleted documents from search, and rejection of phrase syntax (422). All content was synthetic; no external documents or websites were accessed and no AI service was used.

See [verification.md](verification.md), [actual HTTP transcript](demo.txt) and
[demonstration image](demo.png). These results use synthetic data only.

## Learning artifacts and reserved challenge

Read [architecture.md](architecture.md) and [learning-guide.md](learning-guide.md).
The guide contains source-reading order, explanations, prediction/debugging
exercises and interview questions.

Reserved change: **Add safe phrase searching with a documented query grammar and focused tests.** It is deliberately not implemented.
No personal learning completion is claimed.

## Draft résumé evidence

Built a local FastAPI document API with transactionally synchronized SQLite FTS5 search, safely constructed keyword queries, weighted relevance ranking and bounded plain-text excerpts. Verified with 57 automated tests covering native FTS5, ranking/tie order, query safety and index rollback, plus a clean installed-wheel loopback demo; personal learning remains pending.

Review this wording against personal understanding before using it. It describes
implemented evidence, not personal mastery or production experience.

## Limitations and release status

Trusted local synthetic use only; no authentication, uploads, private-document reading, web crawling, AI APIs, embeddings, semantic search, stemming, arbitrary substrings, public backend, automatic migrations, backups or retained-data quota. Plain-text excerpts still require escaping for HTML consumers. SQLite serializes writers; file checks do not eliminate hostile races. Phrase grammar remains unimplemented.

Intended authorized repository: [davidkairu1999/018-searchable-document-api](https://github.com/davidkairu1999/018-searchable-document-api).
No local application blocker remains. Actual publication, matching CI, portfolio
deployment/live checks and index synchronization will be recorded after verification.

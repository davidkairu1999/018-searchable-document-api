# Project 018/100 — Searchable Document API

**Result: PASS. Curriculum status: Implemented. Personal learning: pending.**

This report records verified application publication and the consolidated 011–020 portfolio/index integration. It does not claim personal mastery or completion. Local verification: 2026-12-02T07:23:10.338723+00:00. Live portfolio verification: 2026-12-02T08:04:35.912Z.

## Repository and verified application release

- Public repository: [018-searchable-document-api](https://github.com/davidkairu1999/018-searchable-document-api). Owner: `davidkairu1999`; default branch: `main`.
- Application release SHA: `9429eb20ce78be7d045726cfa47e961574bf26f5`.
- Matching successful application CI: [run 46832298243](https://github.com/davidkairu1999/018-searchable-document-api/actions/runs/46832298243).
- Published file hashes matched the local release tree; the release working tree was clean and synchronized.

This report is an evidence-only follow-up to that tested application release. The consolidated batch handoff records the final report commit and its matching CI after publication.

## Implemented endpoints and features

- GET /health, generated /openapi.json and local /docs.
- POST /documents and GET/PATCH/DELETE /documents/{id} with bounded title/body, normalized tags and UTC timestamps; normalized no-op patches preserve updated_at.
- GET /search accepts 1–10 bounded alphanumeric keywords joined as trusted quoted AND terms, with an optional normalized tag and bounded pagination.
- unicode61 remove_diacritics 2 tokenization; weighted BM25 title 5/body 1, lower scores first and ascending ID ties.
- Hits contain ID, title, score and a whitespace-normalized plain-text excerpt capped at 240 characters; CRUD and index changes commit atomically.

## Architecture, data design and safety

FastAPI/Pydantic contracts call a document service with parameterized SQL and an injected UTC clock. External-content FTS5 indexes title/body, maintained by three triggers in the same transaction as CRUD. Runtime capability and owned-schema checks include expected FTS shadow structures; bounded keyword grammar and sanitized HTTP errors protect the local interface.

- Probe real FTS5 capability and validate application schema plus known shadow structures before use.
- Accept only bounded alphanumeric keywords, quote them individually and join fixed AND expressions; reserve phrase grammar for learning.
- Use title/body weights 5/1 with ascending BM25 and ID ties, normalized tag filtering and capped plain excerpts.
- Keep the launcher on 127.0.0.1, require exclusive owned database initialization, enforce both 8,000-character body and 16 KiB request limits, and use synthetic text only.

## Engineering challenges

- Synchronizing stored content and external-content FTS5 through every create, edit, delete and rollback.
- Separating SQL parameterization from safe FTS grammar construction so user input never becomes arbitrary MATCH syntax.
- Explaining tokenizer/rank semantics, deterministic ties and plain-text output without claiming semantic search or safe raw HTML.

## Actual verification

| Check | Actual result |
|---|---|
| Python / packaging | Python 3.12; independent src package; console and module entry points |
| Automated tests | 57 passed |
| Statement coverage | 453/511 = 88.65% |
| Branch coverage | 84/114 = 73.68% |
| Combined coverage | 85.92% |
| Ruff lint and formatting | Passed |
| Dependency consistency | Passed |
| Pinned dependency audit | Zero known findings across 53 dependencies at execution time |
| Source distribution and wheel | Built successfully |
| Clean installed wheel outside checkout | Passed; isolated import and both entry points |
| Installed loopback HTTP demonstration | Passed, including expected negative outcomes |

The project Python3.12 runtime reports SQLite3.46.0; an actual in-memory FTS5 probe with unicode61 remove_diacritics2 matched cafe to Café. Tests cover native trigger-driven indexing, title-weighted ranking and exact-score ID ties, safe AND keywords/literal operator words, malformed-query rejection, tag pagination, bounded plain-text excerpts, no-op UTC timestamps, and rollback of document/index/tag creation, updates and deletion. Full QA and installed wheel were rerun after the final startup capability-probe ordering refinement.


Actual clean installed-wheel HTTP demo verified document creation and normalized tags, case-insensitive multiword keyword search with a tag filter, cafe matching Café, transactional index changes after editing, no-op timestamp preservation, removal of deleted documents from search, and rejection of phrase syntax (422). All content was synthetic; no external documents or websites were accessed and no AI service was used.

The [actual HTTP transcript](demo.txt) and [rendered demonstration](demo.png) use synthetic fixtures. Tests use only in-process or owned loopback services. Coverage measures in-process paths; installed subprocess checks are recorded separately. Dependency auditing is time-specific and does not guarantee future vulnerability absence. See [verification.md](verification.md) for reproducible evidence and observed dependency warnings.

## Shared publication evidence

- Portfolio commit: `d1c5e692689a43611433dc12d4ea55333dbfb836`.
- Successful validation/deployment: [run 46837738101](https://github.com/davidkairu1999/davidkairu1999.github.io/actions/runs/46837738101).
- Local checks: npm ci, lint, TypeScript, 73 unit/component tests, production build and 20 browser/accessibility tests passed.
- [Live portfolio](https://davidkairu1999.github.io/#project100): all ten new records rendered Implemented with their verified source links and matching demonstration-image hashes. No browser errors or external browser requests were observed.
- Master index commit: `7d666495f7c0a36f7cf656879f1cf01423058bc4`. [Published index](https://github.com/davidkairu1999/project100-index): remote README bytes matched the local file.
- Curriculum totals: **20 Implemented / 100; 0 Completed / 100**. Project 000 is excluded.
- Original 100 IDs, titles, levels and ordering were preserved, along with earlier progress records and learning flags. Projects 001–010, ancestor/profile repositories, global Git/authentication configuration and unrelated projects were not modified by this batch.

## Learning artifacts and reserved independent practice

Read [architecture.md](architecture.md), [learning-guide.md](learning-guide.md), [verification.md](verification.md) and [demo.txt](demo.txt). The guide contains concepts, source-reading order, prediction/debugging exercises and interview questions.

Reserved challenge: **Add safe phrase searching with a documented query grammar and focused tests.** This feature is deliberately unimplemented.

Documentation review, personal code walkthrough and independently implemented change remain **pending**; corresponding portfolio flags remain false.

## Draft résumé evidence

Built a local FastAPI document API with transactionally synchronized SQLite FTS5 search, safely constructed keyword queries, weighted relevance ranking and bounded plain-text excerpts. Verified with 57 automated tests covering native FTS5, ranking/tie order, query safety and index rollback, plus a clean installed-wheel loopback demo; personal learning remains pending.

Review this draft against personal understanding before using it. It records implemented evidence, not independent mastery or production experience.

## Limitations and blockers

Trusted local synthetic use only; no authentication, uploads, private-document reading, web crawling, AI APIs, embeddings, semantic search, stemming, arbitrary substrings, public backend, automatic migrations, backups or retained-data quota. Plain-text excerpts still require escaping for HTML consumers. SQLite serializes writers; file checks do not eliminate hostile races. Phrase grammar remains unimplemented.

No application, publication or shared-integration blocker remains. Personal learning and the reserved challenge remain pending. Project 021 was not started.

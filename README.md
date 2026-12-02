# Project 018 — Searchable Document API

A local FastAPI service for synthetic text documents and SQLite FTS5 keyword
search. Document changes and search-index updates share a transaction. Results
include ranked identifiers, titles and plain-text excerpts.

Quality and release evidence are recorded in [verification](docs/verification.md)
and the [project report](docs/project-report.md). Documentation review, personal
walkthrough and independent practice remain **pending**.

## Install and run

Use Python 3.12 from the repository root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation -e .
document-api --version
mkdir -p .local-data
document-api init-db --database "$PWD/.local-data/documents.sqlite3"
document-api serve --database "$PWD/.local-data/documents.sqlite3" --port 8018
```

Initialization exclusively creates a new owned database and refuses existing
files, including empty ones. Later starts reuse the path with `serve`; serving
does not create missing or adopt unrelated databases. The launcher binds only to
`127.0.0.1`, defaults to `8018` and accepts ports `1024`–`65535`. Stop with Ctrl-C.
The module entry point is `python -m document_api`.

The Python SQLite runtime must support **FTS5**. Initialization and application
opening perform a real capability probe and fail clearly if it is unavailable;
there is no fallback search engine or downloaded SQLite extension.

Local docs: <http://127.0.0.1:8018/docs>.
Generated schema: <http://127.0.0.1:8018/openapi.json>.
Runtime dependencies are FastAPI, Pydantic and Uvicorn; SQLite uses the standard
library. Development requirements pin the dependency environment.

For a separate wheel installation:

```bash
python -m build --no-isolation
python3.12 -m venv .qa/wheel-venv
.qa/wheel-venv/bin/python -m pip install --constraint requirements-dev.txt dist/project100_searchable_document_api-1.0.0-py3-none-any.whl
.qa/wheel-venv/bin/python -m document_api --version
```

## Synthetic example

With a fresh database and the server running:

```bash
curl -i http://127.0.0.1:8018/health
curl -i -X POST http://127.0.0.1:8018/documents \
  -H 'Content-Type: application/json' \
  -d '{"title":"Synthetic Database Notes","body":"Transactions keep document changes and search indexes consistent.","tags":["demo","database"]}'
curl -i http://127.0.0.1:8018/documents/1
curl -i 'http://127.0.0.1:8018/search?q=database%20transactions&tag=demo&limit=10&offset=0'
curl -i -X PATCH http://127.0.0.1:8018/documents/1 \
  -H 'Content-Type: application/json' -d '{"body":"Atomic updates synchronize searchable synthetic records."}'
curl -i 'http://127.0.0.1:8018/search?q=atomic'
curl -i -X DELETE http://127.0.0.1:8018/documents/1
```

Use returned IDs for an existing database. [The actual transcript](docs/demo.txt)
records synthetic execution. There are no file uploads or private-document reads.

## Document and endpoint contract

| Method and path | Behavior | Success |
| --- | --- | --- |
| `GET /health` | Checks database access | `200` |
| `POST /documents` | Creates and indexes a document | `201` |
| `GET /documents/{id}` | Returns stored content | `200` |
| `PATCH /documents/{id}` | Updates supplied fields and their index | `200` |
| `DELETE /documents/{id}` | Deletes content and index entries | `204`, empty body |
| `GET /search` | Returns a ranked, optionally tag-filtered page | `200` |

Creation accepts `title`, `body` and optional `tags`. Titles contain 1–200 printable
characters after trimming. Bodies contain 1–8,000 characters after normalization
and trimming; line feeds and tabs are allowed, and CRLF is normalized. The separate
**16 KiB HTTP body limit counts bytes**, so multibyte text or JSON encoding can
reach that limit before the character bound.

Tags accept at most ten input labels. Each is trimmed/lowercased and must match
`[a-z0-9][a-z0-9_-]{0,31}`; output is sorted and deduplicated. Responses contain
`id`, `title`, `body`, `tags`, UTC `created_at` and UTC `updated_at`.

Patch requires at least one supported non-null field. Omitted fields retain their
values; `tags: []` clears tags. A patch whose normalized content is unchanged keeps
`updated_at` unchanged. IDs and timestamps are server-controlled. Unknown fields
and unsupported query parameters are rejected. There is no unfiltered document
listing endpoint.

## Search grammar, ranking and excerpts

`q` is required and bounded to 200 input characters, then normalized to Unicode
NFC. It contains 1–10 space-separated Unicode alphanumeric keywords, each at most
64 characters; tabs, newlines and other nonprintable characters are rejected. All keywords must match
somewhere in the document's title or body. Punctuation, quotes, wildcards and raw
FTS syntax return `422`. Bare words such as `AND`, `OR` and `NOT` are literal
keywords, not operators. The server quotes accepted keywords and joins them with
its own fixed `AND` expression before binding the expression as a SQL parameter.

The `unicode61 remove_diacritics 2` tokenizer is case-insensitive and folds Latin
diacritics. Search matches tokens, with no stemming, arbitrary substring search,
phrase grammar or semantic/AI interpretation. Tags are an optional exact normalized
filter through the single `tag` parameter; they are not searched as document text.

Results use FTS5 BM25 with title weight 5 and body weight 1. **Lower numeric scores
rank first**; equal scores use ascending document ID. Scores are relative relevance
values, not percentages or probabilities. Changes to the corpus can change scores.

The response contains `items`, `total`, `limit`, `offset`; each item contains
`id`, `title`, `excerpt`, `score`. Limit defaults to 20 (1–100) and offset to zero
(0–10,000). Body excerpts normalize whitespace and are capped at 240 characters without
added highlight markup. They are JSON plain text, not trusted HTML: a browser
consumer must escape them or assign `textContent`, never render them as raw HTML.

## Verify and understand

```bash
mkdir -p .qa
python -m ruff check .
python -m ruff format --check .
python -m pytest --cov=document_api --cov-branch --cov-report=term-missing --cov-report=json --cov-report=xml
python -m pip check
python -m pip_audit --disable-pip --no-deps -r requirements-dev.txt
python -m build --no-isolation
python scripts/verify_wheel.py
# Optional: capture a fresh synthetic demonstration.
python scripts/demo.py --output .qa/demo.txt
```

Actual test/coverage, FTS5 runtime, dependency, packaging, installed-loopback and
published CI evidence belong in verification. [Architecture](docs/architecture.md)
explains external-content FTS5 and transactional triggers. The
[learning guide](docs/learning-guide.md) provides reading order and exercises.

Errors use `{"error":{"code":"...","message":"..."}}`: invalid input/query
`422`, missing documents `404`, oversized body `413`, unavailable storage `503`,
and unexpected failures generic `500`, without raw inputs, SQL or filesystem paths.

This is a trusted local synthetic-data service with no authentication, uploads,
private-file reading, web crawling, AI APIs, embeddings, public backend, automatic
migrations, backups or retained-data quota. SQLite serializes writers; file checks
do not eliminate hostile filesystem races. **Safe phrase searching with a documented
grammar and focused tests** remains the unimplemented independent challenge.
All personal learning stays pending. Code uses the [MIT license](LICENSE).

Primary reference: [SQLite FTS5 documentation](https://www.sqlite.org/fts5.html).

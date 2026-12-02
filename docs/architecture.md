# Architecture — Searchable Document API

## Layers and stored representations

FastAPI routes in `app.py` use bounded Pydantic models from `models.py`.
`service.py` performs CRUD and search with parameterized SQL. `database.py` owns
FTS5 capability checks, schema/file verification and transaction cleanup.
`http_support.py` caps request bytes and sanitizes errors. The factory receives an
initialized database and injectable UTC clock; the CLI binds to loopback only.

The `documents` table owns titles, bodies and timestamps; `document_tags` stores
normalized tags with a document foreign key and cascading deletion. The
`documents_fts` external-content table indexes title/body using document IDs as row IDs.
The index accelerates text lookup; it is not a separate independently edited copy
of the application's content.

```mermaid
flowchart LR
    HTTP[Validated document mutation] --> Transaction[SQLite write transaction]
    Transaction --> Document[(Stored document)]
    Document --> Trigger[Insert/update/delete trigger]
    Trigger --> FTS[(FTS5 index)]
    Query[Validated keywords] --> FTS
    FTS --> Results[Ranked IDs and plain-text excerpts]
```

## Atomic document/index synchronization

Three SQL triggers maintain the external-content index on insertion, update and
deletion. They run inside the same transaction as the document mutation. A failure
rolls back both representations, so a successful edit cannot leave the old body
searchable while returning new document content. Deletion removes the document
and its index terms together.

Updating external-content FTS requires removing the old indexed values and adding
the new values correctly; the application does not assume changing the content
table automatically maintains the index without triggers. The design follows
[SQLite's external-content guidance](https://www.sqlite.org/fts5.html#external_content_tables).

Patches validate supplied fields, reject explicit null and preserve omitted fields.
Normalization precedes comparison, so a no-op patch preserves `updated_at`.
Actual changes use a server clock normalized to UTC. Client-supplied IDs or
timestamps are outside the request contract.

## Safe keyword grammar

The public grammar is a bounded list of space-separated alphanumeric words:
1–10 words, each at most 64 characters, with a 200-character query limit. No
punctuation, quoting syntax, prefix markers, column selectors or boolean operators
are accepted as executable syntax. An alphanumeric word that happens to spell
`AND`, `OR` or `NOT` remains literal data. Queries are NFC-normalized and reject
tabs, newlines and other nonprintable characters.

The service encloses each accepted word in an FTS string and joins those strings
with application-owned `AND`. SQL binds the resulting expression as a value.
These are two separate boundaries: SQL parameters prevent SQL injection, but raw
input inside a bound `MATCH` value would still be interpreted by the FTS grammar.
The deliberately narrow grammar prevents that second problem.

All terms must occur in title/body, possibly in different columns or positions.
No phrase adjacency, stemming, substring, fuzzy or semantic interpretation is
claimed. Phrase support is reserved for independent work.

## Tokenization, ranking and excerpts

FTS5 uses `unicode61 remove_diacritics 2`, providing case-insensitive Unicode token
handling and Latin diacritic folding. This is token matching rather than a
language-aware stemmer. It does not imply that every linguistic variation or
Unicode normalization form is equivalent.

Ranking uses `bm25` with title weight 5 and body weight 1, sorted ascending because
FTS5 assigns lower values to better matches. Document ID is an explicit secondary
sort key. Scores depend on the query and indexed corpus; they are not confidence
probabilities or stable global ratings. The optional normalized tag filter narrows
eligible documents, while tags are excluded from the full-text fields.

Excerpts use the body column's snippet text with empty highlighting markers,
normalized whitespace and a 240-character cap. Original document text may contain markup-like
characters; the absence of inserted HTML does not make it safe to place into an
HTML parser. API consumers must render it as escaped text. The excerpt is bounded
context, not a promise to display every matched term.

See [SQLite FTS5](https://www.sqlite.org/fts5.html) for tokenizer, string, BM25 and
snippet semantics. These choices do not establish a search-quality benchmark.

## Runtime and schema verification

Initialization and application opening actually create/use an FTS5 capability
probe rather than trusting a version string or compile-option name. An unavailable
module produces a controlled failure; no extension is downloaded or loaded.

The schema contains application-owned definitions and SQLite-generated FTS shadow
structures. Ownership checks verify exact application definitions and the expected
shadow structures while allowing known SQLite-generated SQL spelling differences.
Unexpected schema objects are rejected; this is not a permissive adoption of an
arbitrary database merely because it contains a virtual table.

The format uses application ID `0x50313012` and schema version `1`. Initialization
exclusively creates an owner-only `0600` file and rejects existing targets or
reserved companion paths. Normal opening verifies through a read-only connection;
operations recheck file safety and device/inode identity before read/write opening
without implicit creation. Paths reject traversal/symlink parents; files must be
regular, singly linked and, on POSIX, current-user-owned with owner-only access.
Hostile replacement races remain outside the trusted local-directory assumption.

## Transactions, bounds and limitations

Connections are scoped to synchronous operations. Reads use a transaction
snapshot, writes use `BEGIN IMMEDIATE`, foreign keys are enabled and lock waiting
uses a 5,000 ms busy timeout. Exceptions roll back before connection closure.
Search count/page queries share a snapshot, with limit 1–100 and offset 0–10,000.

Title and body limits count characters; the HTTP boundary separately caps actual
received bytes at 16 KiB before JSON parsing. An 8,000-character Unicode body can
exceed the byte limit, as can JSON escaping/overhead. These bounds limit one request
or response page, not the total database size.

There are no uploads, private-file reads, crawlers, AI APIs, embeddings, external
search services, authentication or public deployment. SQLite remains single-writer;
there is no migration framework, backup workflow or retained-data quota. Meaningful
verification covers real FTS5 availability, CRUD/index consistency, ranking/ties,
safe query handling, tag filters and rollback. Actual outcomes belong in verification.

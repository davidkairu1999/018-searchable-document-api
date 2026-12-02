# Learning guide — Searchable Document API

Documentation review, personal walkthrough and independent practice remain
**pending**. Use only synthetic text in the exercises; do not upload or read
private documents.

## New concepts

| Concept | Example |
| --- | --- |
| Full-text index | FTS5 maps indexed words to matching document IDs |
| External content | The document table owns text while FTS5 indexes it |
| Trigger | Each document mutation updates the index in the same transaction |
| Query grammar | Validated alphanumeric keywords become quoted AND terms |
| Tokenization | Case and Latin diacritics are handled by unicode61 |
| Relevance ranking | Weighted BM25 orders lower scores first, then ID |
| Safe output handling | Plain JSON excerpts still require escaping when rendered as HTML |

## Source-reading order

1. Run the README's synthetic CRUD/search sequence against an isolated database.
2. Read `src/document_api/models.py`: trace title/body/tag normalization, patch
   semantics, keyword validation and pagination.
3. Read `database.py`: identify the content table, FTS5 virtual table, three
   maintenance triggers, runtime probe and shadow-schema checks.
4. Read `service.py`: follow create/update/delete, then the generated `MATCH`
   expression, tag filter, rank ordering and excerpt cleanup.
5. Read `app.py`, `http_support.py` and `cli.py`: connect outcomes to HTTP and
   explicit loopback/owned-database configuration.
6. Read tests and scripts: find real FTS queries, deterministic ties, rollback,
   missing-capability behavior and installed-wheel execution.

## Prediction exercises

Predict matched IDs and ordering before trying each synthetic case.

1. Search the same word with different capitalization. What does the tokenizer do?
2. Compare an ordinary Latin accented word with its unaccented spelling.
3. Put one keyword in the title and another in the body. Should a two-word query
   match even without adjacency?
4. Search a literal `OR` word. Why should it not broaden the expression as an operator?
5. Submit quotes, an asterisk or punctuation. Should the API execute FTS syntax?
6. Compare otherwise similar title and body matches. How do the chosen weights
   influence relevance without guaranteeing a universal ordering for every corpus?
7. Give equally ranked documents different IDs. Which appears first?
8. Apply a tag filter absent from otherwise matching documents. What is `total`?
9. Change the body and search for an old unique word. Should the old term survive?
10. Send a patch that normalizes to unchanged content. Should `updated_at` change?

## Debugging exercises

1. **Index maintenance:** inspect each trigger. Explain why direct content changes
   need both old-index removal and new-index insertion for updates.
2. **Rollback:** inspect an injected mutation failure and verify both stored content
   and search results remain at their prior state.
3. **Two parsers:** identify SQL parameters and the separate safe FTS expression.
   Explain why SQL binding alone does not disable MATCH operators.
4. **Rank direction:** find ascending score order and the ID tiebreak. Predict the
   bug from reversing score order.
5. **Body bounds:** compare character count with UTF-8 JSON byte size. Explain why
   a character-valid request can still exceed 16 KiB.
6. **Excerpt rendering:** inspect an excerpt containing synthetic angle brackets.
   Explain why a web consumer should use text rendering rather than raw HTML.
7. **Runtime capability:** locate the actual FTS5 probe. Explain why a Python or
   SQLite version string alone does not prove the module is usable.
8. **Installed execution:** inspect the clean wheel's isolated import and external
   working directory, then explain what source-tree tests could hide.

## Interview questions

- How does a full-text index differ from a substring scan?
- What does an external-content FTS table own, and what remains in the document table?
- Why must document and index mutations share a transaction?
- What does the public multiword grammar mean?
- Why are literal words that resemble operators quoted by the application?
- What are the tokenizer's limits concerning stemming and language semantics?
- Why are lower BM25 scores better in SQLite FTS5?
- Why is a deterministic tiebreak needed in paginated search?
- Why can scores change after adding unrelated documents?
- Why is plain-text JSON not automatically safe for raw HTML insertion?

## Reserved independent challenge — unimplemented

Add safe phrase searching with a documented query grammar and focused tests.
Define how phrases combine with ordinary keywords, how quoting/escaping works,
what invalid syntax does and how bounds apply. Do not expose arbitrary raw FTS
expressions as a shortcut.

Use an explicit parser/representation to build trusted expressions while binding
SQL values. Add tests for adjacency versus separate words, escaped quotes, invalid
or unclosed phrases, operator-like literal text, Unicode, limits, ranking ties and
tag filtering. Keep index transactions and plain-text output intact.

Run quality and installed-wheel checks and explain your design before marking
independent practice complete. Phrase syntax remains absent from the current API.

| Personal activity | Status |
| --- | --- |
| Documentation review | Pending |
| Source walkthrough | Pending |
| Independent phrase-search change | Pending |

**Implemented** describes verified engineering delivery. **Completed** requires
genuine verification of the activities above.

Primary references: [SQLite FTS5](https://www.sqlite.org/fts5.html),
[SQLite transactions](https://www.sqlite.org/lang_transaction.html) and
[Python sqlite3](https://docs.python.org/3.12/library/sqlite3.html).

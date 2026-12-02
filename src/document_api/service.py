"""Document mutations and parameterized keyword search over transactional FTS5."""

import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime

from .database import Database
from .models import DocumentCreate, DocumentPatch, SearchQuery


def utcnow() -> datetime:
    return datetime.now(UTC)


class DocumentError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _document(connection: sqlite3.Connection, document_id: int) -> dict:
    row = connection.execute(
        "SELECT id, title, body, created_at, updated_at FROM documents WHERE id = ?",
        (document_id,),
    ).fetchone()
    if row is None:
        raise DocumentError(404, "Document not found.")
    document = dict(row)
    document["tags"] = [
        tag["tag"]
        for tag in connection.execute(
            "SELECT tag FROM document_tags WHERE document_id = ? ORDER BY tag",
            (document_id,),
        )
    ]
    return document


def _insert_tags(connection: sqlite3.Connection, document_id: int, tags: list[str]):
    connection.executemany(
        "INSERT INTO document_tags (document_id, tag) VALUES (?, ?)",
        [(document_id, tag) for tag in tags],
    )


def search_expression(query: str) -> str:
    """The validated alphanumeric words are always literals, including AND/OR/NOT."""
    return " AND ".join('"' + word.replace('"', '""') + '"' for word in query.split())


class DocumentService:
    def __init__(self, database: Database, *, clock: Callable[[], datetime] = utcnow):
        self.database = database
        self.clock = clock

    def _now(self) -> datetime:
        now = self.clock()
        if (
            not isinstance(now, datetime)
            or now.tzinfo is None
            or now.utcoffset() is None
        ):
            raise ValueError("Clock must return an aware datetime.")
        return now.astimezone(UTC)

    def create_document(self, data: DocumentCreate) -> dict:
        with self.database.connection(write=True) as connection:
            now = self._now().isoformat(timespec="microseconds")
            inserted = connection.execute(
                "INSERT INTO documents (title, body, created_at, updated_at) "
                "VALUES (?, ?, ?, ?)",
                (data.title, data.body, now, now),
            )
            _insert_tags(connection, inserted.lastrowid, data.tags)
            return _document(connection, inserted.lastrowid)

    def get_document(self, document_id: int) -> dict:
        with self.database.connection() as connection:
            return _document(connection, document_id)

    def update_document(self, document_id: int, patch: DocumentPatch) -> dict:
        changes = patch.model_dump(exclude_unset=True)
        with self.database.connection(write=True) as connection:
            document = _document(connection, document_id)
            if all(document[field] == value for field, value in changes.items()):
                return document
            now = self._now()
            if now < datetime.fromisoformat(document["updated_at"]):
                raise ValueError("Clock cannot precede the last document update.")
            document.update(changes)
            # The owned trigger updates the FTS index in this same transaction.
            connection.execute(
                "UPDATE documents SET title = ?, body = ?, updated_at = ? WHERE id = ?",
                (
                    document["title"],
                    document["body"],
                    now.isoformat(timespec="microseconds"),
                    document_id,
                ),
            )
            if "tags" in changes:
                connection.execute(
                    "DELETE FROM document_tags WHERE document_id = ?", (document_id,)
                )
                _insert_tags(connection, document_id, document["tags"])
            return _document(connection, document_id)

    def delete_document(self, document_id: int) -> None:
        with self.database.connection(write=True) as connection:
            deleted = connection.execute(
                "DELETE FROM documents WHERE id = ?", (document_id,)
            )
            if deleted.rowcount != 1:
                raise DocumentError(404, "Document not found.")

    def search(self, query: SearchQuery) -> dict:
        expression = search_expression(query.q)
        source = (
            " FROM documents_fts JOIN documents d ON d.id = documents_fts.rowid "
            "WHERE documents_fts MATCH ?"
        )
        parameters = [expression]
        if query.tag is not None:
            source += (
                " AND EXISTS (SELECT 1 FROM document_tags t "
                "WHERE t.document_id = d.id AND t.tag = ?)"
            )
            parameters.append(query.tag)
        with self.database.connection() as connection:
            total = connection.execute(
                "SELECT count(*)" + source, parameters
            ).fetchone()[0]
            rows = connection.execute(
                "SELECT d.id, d.title, "
                "snippet(documents_fts, 1, '', '', ' … ', 24) AS excerpt, "
                "bm25(documents_fts, 5.0, 1.0) AS score"
                + source
                + " ORDER BY score ASC, d.id ASC LIMIT ? OFFSET ?",
                [*parameters, query.limit, query.offset],
            ).fetchall()
            items = []
            for row in rows:
                item = dict(row)
                item["excerpt"] = " ".join(item["excerpt"].split())[:240]
                items.append(item)
            return {
                "items": items,
                "total": total,
                "limit": query.limit,
                "offset": query.offset,
            }

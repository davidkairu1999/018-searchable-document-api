"""Actual FTS5 availability, trigger indexing and owned database safety."""

import os
import sqlite3

import pytest

from document_api.database import (
    APPLICATION_ID,
    SCHEMA_VERSION,
    Database,
    DatabaseError,
    initialize_database,
)


def test_supported_sqlite_has_real_fts5_and_unicode_tokenizer():
    with sqlite3.connect(":memory:") as connection:
        connection.execute(
            "CREATE VIRTUAL TABLE probe USING fts5(body, "
            "tokenize='unicode61 remove_diacritics 2')"
        )
        connection.execute("INSERT INTO probe(body) VALUES(?)", ("Café astronomy",))
        assert (
            connection.execute(
                "SELECT rowid FROM probe WHERE probe MATCH ?",
                ('"CAFE" AND "astronomy"',),
            ).fetchone()[0]
            == 1
        )


def test_owned_fts_schema_scoped_connections_and_query_only_reads(db_path):
    database = Database(db_path)
    assert db_path.stat().st_mode & 0o777 == 0o600
    for write in (False, True):
        with database.connection(write=write) as connection:
            assert (
                connection.execute("PRAGMA application_id").fetchone()[0]
                == APPLICATION_ID
            )
            assert (
                connection.execute("PRAGMA user_version").fetchone()[0]
                == SCHEMA_VERSION
            )
            assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
            assert connection.in_transaction
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_schema WHERE type='table'"
                )
            }
            assert {"documents", "document_tags", "documents_fts"} <= tables
            assert (
                connection.execute(
                    "SELECT COUNT(*) FROM sqlite_schema WHERE type='trigger'"
                ).fetchone()[0]
                == 3
            )
            if not write:
                with pytest.raises(sqlite3.OperationalError):
                    connection.execute("CREATE TABLE forbidden(value TEXT)")
        with pytest.raises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")


def test_tags_foreign_key_and_database_triggers_index_direct_changes(db_path):
    database = Database(db_path)
    with pytest.raises(sqlite3.IntegrityError):
        with database.connection(write=True) as connection:
            connection.execute(
                "INSERT INTO document_tags(document_id,tag) VALUES(?,?)",
                (99999, "synthetic"),
            )
    with database.connection(write=True) as connection:
        inserted = connection.execute(
            "INSERT INTO documents(title,body,created_at,updated_at) VALUES(?,?,?,?)",
            (
                "Directneedle",
                "Synthetic body",
                "2026-12-02T12:00:00+00:00",
                "2026-12-02T12:00:00+00:00",
            ),
        )
        identifier = inserted.lastrowid
        assert (
            connection.execute(
                "SELECT rowid FROM documents_fts WHERE documents_fts MATCH ?",
                ('"Directneedle"',),
            ).fetchone()[0]
            == identifier
        )
        connection.execute(
            "UPDATE documents SET title=? WHERE id=?", ("Changedneedle", identifier)
        )
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM documents_fts WHERE documents_fts MATCH ?",
                ('"Directneedle"',),
            ).fetchone()[0]
            == 0
        )
        assert (
            connection.execute(
                "SELECT rowid FROM documents_fts WHERE documents_fts MATCH ?",
                ('"Changedneedle"',),
            ).fetchone()[0]
            == identifier
        )
        connection.execute("DELETE FROM documents WHERE id=?", (identifier,))
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM documents_fts WHERE documents_fts MATCH ?",
                ('"Changedneedle"',),
            ).fetchone()[0]
            == 0
        )


def test_unrelated_and_foreign_databases_are_never_adopted(tmp_path, db_path):
    unrelated = tmp_path / "unrelated.sqlite3"
    with sqlite3.connect(unrelated) as connection:
        connection.execute("CREATE TABLE unrelated(value TEXT)")
    unrelated.chmod(0o600)
    before = unrelated.read_bytes()
    with pytest.raises(DatabaseError):
        initialize_database(unrelated)
    with pytest.raises(DatabaseError):
        Database(unrelated)
    assert unrelated.read_bytes() == before
    with sqlite3.connect(db_path) as connection:
        connection.execute(f"PRAGMA application_id={APPLICATION_ID + 1}")
    with pytest.raises(DatabaseError):
        Database(db_path)


def test_unsafe_links_permissions_and_file_replacement_are_refused(tmp_path, db_path):
    database = Database(db_path)
    link = tmp_path / "linked.sqlite3"
    link.symlink_to(db_path)
    with pytest.raises(DatabaseError):
        Database(link)
    hard = tmp_path / "hard.sqlite3"
    os.link(db_path, hard)
    with pytest.raises(DatabaseError):
        Database(db_path)
    hard.unlink()
    db_path.chmod(0o644)
    with pytest.raises(DatabaseError):
        Database(db_path)
    db_path.chmod(0o600)
    db_path.rename(db_path.with_suffix(".preserved"))
    initialize_database(db_path)
    with pytest.raises(DatabaseError):
        with database.connection():
            pass


def test_unrecognized_schema_and_missing_index_trigger_are_refused(db_path):
    with sqlite3.connect(db_path) as connection:
        name = connection.execute(
            "SELECT name FROM sqlite_schema WHERE type='trigger' ORDER BY name LIMIT 1"
        ).fetchone()[0]
        assert name.replace("_", "").isalnum()
        connection.execute(f'DROP TRIGGER "{name}"')
    with pytest.raises(DatabaseError, match="schema"):
        Database(db_path)

"""Document, tags and FTS trigger changes commit or roll back together."""

import sqlite3
from contextlib import contextmanager


def test_late_database_failures_roll_back_create_patch_delete_and_index(
    client, app, monkeypatch
):
    created = client.post(
        "/documents",
        json={"title": "Originalneedle", "body": "Originalbody", "tags": ["original"]},
    )
    assert created.status_code == 201
    original_doc = created.json()
    identifier = original_doc["id"]
    original_connection = app.state.database.connection

    @contextmanager
    def failing(*, write=False):
        with original_connection(write=write) as connection:
            yield connection
            if write:
                raise sqlite3.OperationalError("synthetic-private-commit-detail")

    monkeypatch.setattr(app.state.database, "connection", failing)
    responses = [
        client.post(
            "/documents",
            json={
                "title": "Failedcreate",
                "body": "Synthetic body",
                "tags": ["failed"],
            },
        ),
        client.patch(
            f"/documents/{identifier}",
            json={
                "title": "Failedpatch",
                "body": "Replacementbody",
                "tags": ["replacement"],
            },
        ),
        client.delete(f"/documents/{identifier}"),
    ]
    for response in responses:
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "database_unavailable"
        assert "synthetic-private" not in response.text
    assert client.get(f"/documents/{identifier}").json() == original_doc
    for query in ("Failedcreate", "Failedpatch", "Replacementbody"):
        assert client.get("/search", params={"q": query}).json()["total"] == 0
    response = client.get(
        "/search", params={"q": "Originalneedle Originalbody", "tag": "original"}
    )
    assert response.json()["total"] == 1
    with original_connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 1
        assert (
            connection.execute("SELECT tag FROM document_tags").fetchone()[0]
            == "original"
        )

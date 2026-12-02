"""Document CRUD and safe, ranked searches using the real FTS5 index."""

import math
from datetime import UTC, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from document_api.app import create_app


def create(
    client, title="Synthetic guide", body="Synthetic astronomy notes", tags=None
):
    data = {"title": title, "body": body}
    if tags is not None:
        data["tags"] = tags
    response = client.post("/documents", json=data)
    assert response.status_code == 201
    document = response.json()
    assert set(document) == {"id", "title", "body", "tags", "created_at", "updated_at"}
    return document


def search(client, query, **params):
    response = client.get("/search", params={"q": query, **params})
    assert response.status_code == 200
    page = response.json()
    assert set(page) == {"items", "total", "limit", "offset"}
    for hit in page["items"]:
        assert set(hit) == {"id", "title", "excerpt", "score"}
        assert isinstance(hit["score"], float) and math.isfinite(hit["score"])
        assert len(hit["excerpt"]) <= 240
    return page


def assert_error(response, status, code):
    assert response.status_code == status
    data = response.json()
    assert set(data) == {"error"}
    assert set(data["error"]) == {"code", "message"}
    assert data["error"]["code"] == code
    assert data["error"]["message"]


def test_health_docs_creation_normalization_and_initial_index(client, clock):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    assert "/search" in client.get("/openapi.json").json()["paths"]
    document = create(
        client,
        "  Fictional guide  ",
        "  First line\r\nAstronomy\tpractice  ",
        [" Study ", "science", "STUDY"],
    )
    assert document["title"] == "Fictional guide"
    assert document["body"] == "First line\nAstronomy\tpractice"
    assert document["tags"] == ["science", "study"]
    assert datetime.fromisoformat(document["created_at"]) == clock.value
    assert document["created_at"] == document["updated_at"]
    assert client.get(f"/documents/{document['id']}").json() == document
    assert [hit["id"] for hit in search(client, "astronomy")["items"]] == [
        document["id"]
    ]


def test_patch_updates_index_and_tags_but_normalized_noop_preserves_timestamp(
    client, clock
):
    document = create(client, "Oldtitle", "Oldbody", ["original"])
    clock.value += timedelta(minutes=1)
    no_op = client.patch(
        f"/documents/{document['id']}",
        json={"title": " Oldtitle ", "tags": ["ORIGINAL", "original"]},
    )
    assert no_op.status_code == 200 and no_op.json() == document
    clock.value = datetime(2026, 12, 2, 15, 2, tzinfo=timezone(timedelta(hours=3)))
    updated = client.patch(
        f"/documents/{document['id']}",
        json={"title": "Newtitle", "body": "Newbody", "tags": ["replacement"]},
    )
    assert updated.status_code == 200
    changed = updated.json()
    assert (
        changed["id"] == document["id"]
        and changed["created_at"] == document["created_at"]
    )
    assert datetime.fromisoformat(changed["updated_at"]) == datetime(
        2026, 12, 2, 12, 2, tzinfo=UTC
    )
    for obsolete in ("Oldtitle", "Oldbody"):
        assert search(client, obsolete)["total"] == 0
    assert search(client, "Newtitle Newbody", tag="replacement")["total"] == 1
    assert search(client, "Newbody", tag="original")["total"] == 0
    cleared = client.patch(f"/documents/{document['id']}", json={"tags": []})
    assert cleared.status_code == 200 and cleared.json()["tags"] == []


def test_deletion_removes_document_tags_and_search_entries(client, app):
    document = create(client, body="Deletionneedle", tags=["synthetic"])
    response = client.delete(f"/documents/{document['id']}")
    assert response.status_code == 204 and response.content == b""
    assert search(client, "Deletionneedle")["total"] == 0
    assert_error(client.get(f"/documents/{document['id']}"), 404, "not_found")
    assert_error(client.delete(f"/documents/{document['id']}"), 404, "not_found")
    with app.state.database.connection() as connection:
        assert (
            connection.execute("SELECT COUNT(*) FROM document_tags").fetchone()[0] == 0
        )


@pytest.mark.parametrize(
    "case",
    [
        "title-empty",
        "title-long",
        "title-control",
        "body-empty",
        "body-long",
        "body-control",
        "tag-format",
        "tag-unicode",
        "tag-count",
        "extra",
    ],
)
def test_invalid_document_inputs_are_rejected_without_indexing(client, case):
    data = {"title": "Synthetic guide", "body": "Validationneedle", "tags": []}
    changes = {
        "title-empty": ("title", " "),
        "title-long": ("title", "x" * 201),
        "title-control": ("title", "first\nsecond"),
        "body-empty": ("body", " \n\t"),
        "body-long": ("body", "x" * 8001),
        "body-control": ("body", "first\x00second"),
        "tag-format": ("tags", ["bad tag"]),
        "tag-unicode": ("tags", ["café"]),
        "tag-count": ("tags", ["repeated"] * 11),
        "extra": ("file_path", "synthetic.txt"),
    }
    field, value = changes[case]
    data[field] = value
    assert_error(client.post("/documents", json=data), 422, "invalid_request")
    assert search(client, "Validationneedle")["total"] == 0


@pytest.mark.parametrize(
    "patch",
    [
        {},
        {"title": None},
        {"body": None},
        {"tags": None},
        {"updated_at": "2027-01-01T00:00:00Z"},
    ],
)
def test_invalid_partial_updates_leave_document_unchanged(client, patch):
    original = create(client)
    assert_error(
        client.patch(f"/documents/{original['id']}", json=patch), 422, "invalid_request"
    )
    assert client.get(f"/documents/{original['id']}").json() == original


def test_actual_unicode61_case_diacritic_and_multiword_and_semantics(client):
    both = create(client, "Café lunar", "Synthetic archive")
    create(client, "Lunar only", "Separate notes")
    create(client, "Archive only", "Separate notes")
    assert [hit["id"] for hit in search(client, "CAFE")["items"]] == [both["id"]]
    assert [hit["id"] for hit in search(client, "lUnAr ArChIvE")["items"]] == [
        both["id"]
    ]
    assert search(client, "unknownterm")["items"] == []


def test_title_weight_ranks_above_equal_length_body_match(client):
    title_match = create(client, "Quasar", "synthetic neutral paragraph")
    body_match = create(client, "Reference", "quasar neutral paragraph")
    hits = search(client, "quasar")["items"]
    assert [hit["id"] for hit in hits] == [title_match["id"], body_match["id"]]
    assert hits[0]["score"] < hits[1]["score"]


def test_identical_score_ties_use_id_order_with_tag_filter_and_pagination(client):
    docs = [
        create(
            client,
            "Tiekeyword",
            "identical body text",
            ["odd" if index % 2 else "even"],
        )
        for index in range(4)
    ]
    all_hits = search(client, "tiekeyword")
    assert [hit["id"] for hit in all_hits["items"]] == [doc["id"] for doc in docs]
    assert len({hit["score"] for hit in all_hits["items"]}) == 1
    page = search(client, "tiekeyword", limit=1, offset=2)
    assert page == {
        "items": [all_hits["items"][2]],
        "total": 4,
        "limit": 1,
        "offset": 2,
    }
    filtered = search(client, "tiekeyword", tag=" ODD ", limit=1, offset=1)
    assert filtered["total"] == 2
    assert [hit["id"] for hit in filtered["items"]] == [docs[3]["id"]]
    assert search(client, "tiekeyword", offset=4)["items"] == []


@pytest.mark.parametrize(
    "case",
    [
        "empty",
        "phrase",
        "wildcard",
        "fts-column",
        "operator",
        "sql",
        "many-terms",
        "long-term",
        "long-query",
    ],
)
def test_raw_syntax_and_oversized_queries_are_rejected_safely(client, case):
    document = create(client, "Searchsentinel", "Synthetic archive")
    queries = {
        "empty": " ",
        "phrase": '"synthetic archive"',
        "wildcard": "synthetic*",
        "fts-column": "title:synthetic",
        "operator": "synthetic OR (archive)",
        "sql": "x'; DELETE FROM documents; --",
        "many-terms": " ".join(["word"] * 11),
        "long-term": "x" * 65,
        "long-query": " ".join(["x" * 30] * 7),
    }
    assert_error(
        client.get("/search", params={"q": queries[case]}), 422, "invalid_request"
    )
    assert client.get(f"/documents/{document['id']}").json() == document
    assert search(client, "searchsentinel")["total"] == 1


def test_bare_fts_operator_words_are_literals_not_executable_syntax(client):
    literal = create(client, "Literal words", "alpha OR beta AND gamma NOT delta")
    create(client, "Alternative", "alpha beta gamma delta")
    for query in ("OR", "AND", "NOT", "alpha OR beta"):
        assert [hit["id"] for hit in search(client, query)["items"]] == [literal["id"]]


def test_excerpts_are_bounded_plain_text_json_without_highlighting_markup(client):
    create(
        client,
        "Synthetic markup",
        "<script>syntheticneedle</script>\n\t" + "plain words " * 100,
    )
    response = client.get("/search", params={"q": "syntheticneedle"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    excerpt = response.json()["items"][0]["excerpt"]
    assert "<script>syntheticneedle</script>" in excerpt
    assert "<b>" not in excerpt and "<mark>" not in excerpt
    assert "\n" not in excerpt and "\t" not in excerpt and len(excerpt) <= 240


def test_query_bounds_missing_document_and_persistence(client, db_path, clock):
    document = create(client, "Persistentneedle", "Synthetic body", ["retained"])
    for params in (
        {},
        {"q": "needle", "limit": 0},
        {"q": "needle", "limit": 101},
        {"q": "needle", "offset": -1},
        {"q": "needle", "offset": 10001},
        {"q": "needle", "unexpected": "value"},
    ):
        assert_error(client.get("/search", params=params), 422, "invalid_request")
    assert_error(client.get("/documents/99999"), 404, "not_found")
    assert_error(
        client.patch("/documents/99999", json={"title": "Missing"}), 404, "not_found"
    )
    assert_error(client.get("/documents/0"), 422, "invalid_request")
    expected = search(client, "persistentneedle", tag="retained")
    with TestClient(create_app(db_path, clock=clock)) as reopened:
        assert reopened.get(f"/documents/{document['id']}").json() == document
        assert search(reopened, "persistentneedle", tag="retained") == expected

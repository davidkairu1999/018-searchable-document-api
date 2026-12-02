"""Application factory for local text documents and FTS5 keyword search."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path as FilePath
from typing import Annotated

from fastapi import Depends, FastAPI, Path, Query, Response

from .database import Database
from .http_support import error_response, install_handlers
from .models import (
    MAX_ID,
    Document,
    DocumentCreate,
    DocumentPatch,
    ErrorResponse,
    Health,
    NoQuery,
    SearchPage,
    SearchQuery,
)
from .service import DocumentError, DocumentService, utcnow

RecordId = Annotated[int, Path(ge=1, le=MAX_ID)]


def no_query_parameters(query: Annotated[NoQuery, Query()]) -> None:
    """Validate the absence of unsupported query parameters on CRUD endpoints."""


def create_app(
    database_path: str | FilePath,
    *,
    clock: Callable[[], datetime] = utcnow,
) -> FastAPI:
    database = Database(database_path)
    service = DocumentService(database, clock=clock)
    app = FastAPI(
        title="Project 018 — Searchable Document API",
        version="1.0.0",
        description="Local text documents and bounded keyword-only SQLite FTS5 search.",
        responses={
            status: {"model": ErrorResponse} for status in (404, 413, 422, 500, 503)
        },
    )
    app.state.database = database
    app.state.service = service
    install_handlers(app)
    no_query = [Depends(no_query_parameters)]

    @app.exception_handler(DocumentError)
    async def document_error(request, error):
        return error_response(error.status_code, "not_found", error.message)

    @app.get("/health", response_model=Health, dependencies=no_query)
    def health():
        with database.connection() as connection:
            connection.execute("SELECT 1")
        return {"status": "ok"}

    @app.post(
        "/documents", response_model=Document, status_code=201, dependencies=no_query
    )
    def create_document(data: DocumentCreate):
        return service.create_document(data)

    @app.get("/documents/{document_id}", response_model=Document, dependencies=no_query)
    def get_document(document_id: RecordId):
        return service.get_document(document_id)

    @app.patch(
        "/documents/{document_id}", response_model=Document, dependencies=no_query
    )
    def update_document(document_id: RecordId, data: DocumentPatch):
        return service.update_document(document_id, data)

    @app.delete("/documents/{document_id}", status_code=204, dependencies=no_query)
    def delete_document(document_id: RecordId):
        service.delete_document(document_id)
        return Response(status_code=204)

    @app.get("/search", response_model=SearchPage)
    def search(query: Annotated[SearchQuery, Query()]):
        return service.search(query)

    return app

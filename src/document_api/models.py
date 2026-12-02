"""Bounded document bodies, normalized tags and keyword-only search inputs."""

import re
import unicodedata
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    FiniteFloat,
    StrictInt,
    model_validator,
)

MAX_ID = 2**63 - 1


def clean_title(value):
    if not isinstance(value, str) or not value.isprintable():
        raise ValueError("Titles must contain printable characters.")
    return value.strip()


def clean_body(value):
    if not isinstance(value, str):
        raise ValueError("Document body must be text.")
    value = value.replace("\r\n", "\n")
    if any(
        not character.isprintable() and character not in "\n\t" for character in value
    ):
        raise ValueError("Document body contains unsupported control characters.")
    return value.strip()


def normalize_tag(value):
    if not isinstance(value, str) or not value.isascii() or not value.isprintable():
        raise ValueError("Tags must contain printable ASCII characters.")
    value = value.strip().lower()
    if re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", value) is None:
        raise ValueError("Use a bounded tag containing letters, digits or separators.")
    return value


def normalize_tags(value: list[str]) -> list[str]:
    return sorted(set(value))


def keyword_query(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 200:
        raise ValueError("Search requires a bounded keyword query.")
    value = unicodedata.normalize("NFC", value)
    if any(not character.isprintable() for character in value):
        raise ValueError("Search keywords must be printable.")
    words = value.split()
    if not 1 <= len(words) <= 10 or any(
        not word.isalnum() or len(word) > 64 for word in words
    ):
        raise ValueError("Use up to ten alphanumeric keywords separated by spaces.")
    return " ".join(words)


def to_utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


Title = Annotated[
    str, BeforeValidator(clean_title), Field(min_length=1, max_length=200)
]
Body = Annotated[str, BeforeValidator(clean_body), Field(min_length=1, max_length=8000)]
Tag = Annotated[str, BeforeValidator(normalize_tag)]
Tags = Annotated[list[Tag], Field(max_length=10), AfterValidator(normalize_tags)]
Identifier = Annotated[StrictInt, Field(ge=1, le=MAX_ID)]
UTCDateTime = Annotated[AwareDatetime, AfterValidator(to_utc)]


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoQuery(APIModel):
    """CRUD endpoints accept no query parameters."""


class DocumentCreate(APIModel):
    title: Title
    body: Body = Field(repr=False)
    tags: Tags = Field(default_factory=list)


class DocumentPatch(APIModel):
    title: Title | None = None
    body: Body | None = Field(default=None, repr=False)
    tags: Tags | None = None

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set or any(
            getattr(self, field) is None for field in self.model_fields_set
        ):
            raise ValueError("Provide at least one non-null document field.")
        return self


class Document(DocumentCreate):
    id: Identifier
    created_at: UTCDateTime
    updated_at: UTCDateTime


class SearchQuery(APIModel):
    q: Annotated[str, BeforeValidator(keyword_query)]
    tag: Tag | None = None
    limit: Annotated[int, Field(ge=1, le=100)] = 20
    offset: Annotated[int, Field(ge=0, le=10000)] = 0


class SearchHit(APIModel):
    id: Identifier
    title: Title
    excerpt: Annotated[str, Field(max_length=240)]
    score: FiniteFloat


class SearchPage(APIModel):
    items: list[SearchHit]
    total: Annotated[StrictInt, Field(ge=0)]
    limit: Annotated[StrictInt, Field(ge=1, le=100)]
    offset: Annotated[StrictInt, Field(ge=0, le=10000)]


class Health(APIModel):
    status: Literal["ok"]


class ErrorDetail(APIModel):
    code: str
    message: str


class ErrorResponse(APIModel):
    error: ErrorDetail

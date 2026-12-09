from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.genre import GenreResponse
from src.schemas.platform import PlatformResponse

TitleType = Literal["movie", "show"]


class TitleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    release_year: int = Field(ge=1888, le=2100)
    duration_minutes: int | None = Field(default=None, gt=0, le=10000)
    rating: float | None = Field(default=None, ge=0.0, le=10.0)
    title_type: TitleType
    genre_ids: list[int] = Field(default_factory=list)
    platform_ids: list[int] = Field(default_factory=list)

    model_config = ConfigDict(str_strip_whitespace=True)


class TitleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    release_year: int | None = Field(default=None, ge=1888, le=2100)
    duration_minutes: int | None = Field(default=None, gt=0, le=10000)
    rating: float | None = Field(default=None, ge=0.0, le=10.0)
    title_type: TitleType | None = None
    genre_ids: list[int] | None = None
    platform_ids: list[int] | None = None

    model_config = ConfigDict(str_strip_whitespace=True)


class TitleResponse(BaseModel):
    id: int
    name: str
    description: str | None
    release_year: int
    duration_minutes: int | None
    rating: float | None
    title_type: str
    created_at: datetime
    genres: list[GenreResponse] = Field(default_factory=list)
    platforms: list[PlatformResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class PaginatedTitleResponse(BaseModel):
    items: list[TitleResponse]
    total: int
    limit: int
    offset: int
    cached: bool = False

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class PlatformCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    website_url: HttpUrl | None = None
    is_active: bool = True

    model_config = ConfigDict(str_strip_whitespace=True)


class PlatformUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    website_url: HttpUrl | None = None
    is_active: bool | None = None

    model_config = ConfigDict(str_strip_whitespace=True)


class PlatformResponse(BaseModel):
    id: int
    name: str
    website_url: str | None
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

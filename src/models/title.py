from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.associations import title_genres, title_platforms
from src.models.base import Base

if TYPE_CHECKING:
    from src.models.genre import Genre
    from src.models.platform import Platform


class Title(Base):
    __tablename__ = "titles"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        index=True,
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    release_year: Mapped[int] = mapped_column(
        Integer,
        index=True,
        nullable=False,
    )

    duration_minutes: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    rating: Mapped[float | None] = mapped_column(
        Float,
        index=True,
        nullable=True,
    )

    title_type: Mapped[str] = mapped_column(
        String(50),
        index=True,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    genres: Mapped[list[Genre]] = relationship(
        "Genre",
        secondary=title_genres,
        back_populates="titles",
        lazy="selectin",
    )

    platforms: Mapped[list[Platform]] = relationship(
        "Platform",
        secondary=title_platforms,
        back_populates="titles",
        lazy="selectin",
    )

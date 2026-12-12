from sqlalchemy import Column, ForeignKey, Index, Table

from src.models.base import Base

title_genres = Table(
    "title_genres",
    Base.metadata,
    Column(
        "title_id",
        ForeignKey("titles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "genre_id",
        ForeignKey("genres.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Index("ix_title_genres_genre_id", "genre_id"),
)

title_platforms = Table(
    "title_platforms",
    Base.metadata,
    Column(
        "title_id",
        ForeignKey("titles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "platform_id",
        ForeignKey("platforms.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Index("ix_title_platforms_platform_id", "platform_id"),
)

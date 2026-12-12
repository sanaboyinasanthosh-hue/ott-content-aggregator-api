"""add title-genre-platform relationships and search indexes

Revision ID: a1b2c3d4e5f6
Revises: 638a246483e6
Create Date: 2026-12-08 10:15:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: str | Sequence[str] | None = "638a246483e6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add M2M association tables and indexes for optimized filtering."""
    op.create_table(
        "title_genres",
        sa.Column("title_id", sa.Integer(), nullable=False),
        sa.Column("genre_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["genre_id"], ["genres.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["title_id"], ["titles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("title_id", "genre_id"),
    )
    op.create_index("ix_title_genres_genre_id", "title_genres", ["genre_id"], unique=False)

    op.create_table(
        "title_platforms",
        sa.Column("title_id", sa.Integer(), nullable=False),
        sa.Column("platform_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["platform_id"], ["platforms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["title_id"], ["titles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("title_id", "platform_id"),
    )
    op.create_index(
        "ix_title_platforms_platform_id",
        "title_platforms",
        ["platform_id"],
        unique=False,
    )

    op.create_index(op.f("ix_titles_name"), "titles", ["name"], unique=False)
    op.create_index(
        op.f("ix_titles_release_year"), "titles", ["release_year"], unique=False
    )
    op.create_index(op.f("ix_titles_rating"), "titles", ["rating"], unique=False)
    op.create_index(op.f("ix_titles_title_type"), "titles", ["title_type"], unique=False)
    op.create_index(op.f("ix_genres_name"), "genres", ["name"], unique=True)
    op.create_index(op.f("ix_platforms_name"), "platforms", ["name"], unique=True)


def downgrade() -> None:
    """Drop added indexes and M2M association tables."""
    op.drop_index(op.f("ix_platforms_name"), table_name="platforms")
    op.drop_index(op.f("ix_genres_name"), table_name="genres")
    op.drop_index(op.f("ix_titles_title_type"), table_name="titles")
    op.drop_index(op.f("ix_titles_rating"), table_name="titles")
    op.drop_index(op.f("ix_titles_release_year"), table_name="titles")
    op.drop_index(op.f("ix_titles_name"), table_name="titles")

    op.drop_index("ix_title_platforms_platform_id", table_name="title_platforms")
    op.drop_table("title_platforms")

    op.drop_index("ix_title_genres_genre_id", table_name="title_genres")
    op.drop_table("title_genres")

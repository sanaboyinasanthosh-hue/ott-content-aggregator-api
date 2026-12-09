from src.models.associations import title_genres, title_platforms
from src.models.base import Base
from src.models.genre import Genre
from src.models.platform import Platform
from src.models.title import Title
from src.models.user import User

__all__ = [
    "Base",
    "User",
    "Title",
    "Genre",
    "Platform",
    "title_genres",
    "title_platforms",
]

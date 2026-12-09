from src.schemas.common import (
    DatabaseHealthResponse,
    HealthResponse,
    MessageResponse,
    RootResponse,
)
from src.schemas.genre import GenreCreate, GenreResponse, GenreUpdate
from src.schemas.platform import PlatformCreate, PlatformResponse, PlatformUpdate
from src.schemas.sync import SyncJobResponse, SyncJobStatusResponse
from src.schemas.title import (
    PaginatedTitleResponse,
    TitleCreate,
    TitleResponse,
    TitleUpdate,
)
from src.schemas.user import (
    LoginRequest,
    LoginResponse,
    TokenResponse,
    UserCreate,
    UserResponse,
)

__all__ = [
    "DatabaseHealthResponse",
    "GenreCreate",
    "GenreResponse",
    "GenreUpdate",
    "HealthResponse",
    "LoginRequest",
    "LoginResponse",
    "MessageResponse",
    "PaginatedTitleResponse",
    "PlatformCreate",
    "PlatformResponse",
    "PlatformUpdate",
    "RootResponse",
    "SyncJobResponse",
    "SyncJobStatusResponse",
    "TitleCreate",
    "TitleResponse",
    "TitleUpdate",
    "TokenResponse",
    "UserCreate",
    "UserResponse",
]

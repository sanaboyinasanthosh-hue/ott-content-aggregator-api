from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.security import hash_password, verify_password
from src.models.user import User
from src.schemas.user import UserCreate


async def register_user(
    db: AsyncSession,
    user_data: UserCreate,
) -> User:
    normalized_email = str(user_data.email).strip().lower()

    result = await db.execute(
        select(User).where(User.email == normalized_email)
    )
    existing_user = result.scalar_one_or_none()
    if existing_user is not None:
        raise ValueError("Email already registered")

    new_user = User(
        username=user_data.username,
        email=normalized_email,
        hashed_password=hash_password(user_data.password),
    )

    db.add(new_user)
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise ValueError("Email already registered") from error

    await db.refresh(new_user)
    return new_user


async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str,
) -> User | None:
    normalized_email = email.strip().lower()

    result = await db.execute(
        select(User).where(User.email == normalized_email)
    )
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        return None

    if not verify_password(password, user.hashed_password):
        return None

    return user


async def get_user_by_id(
    db: AsyncSession,
    user_id: int,
) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()

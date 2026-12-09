from datetime import timedelta

import pytest

from src.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_is_hashed() -> None:
    password = "MyPassword123"
    hashed = hash_password(password)
    assert hashed != password


def test_correct_password_verification() -> None:
    password = "MyPassword123"
    hashed = hash_password(password)
    assert verify_password(password, hashed) is True


def test_wrong_password_verification() -> None:
    password = "MyPassword123"
    hashed = hash_password(password)
    assert verify_password("WrongPassword123", hashed) is False


def test_same_password_generates_different_hashes() -> None:
    password = "MyPassword123"
    hash1 = hash_password(password)
    hash2 = hash_password(password)
    assert hash1 != hash2
    assert verify_password(password, hash1) is True
    assert verify_password(password, hash2) is True


def test_jwt_create_and_decode() -> None:
    token = create_access_token(
        subject="42",
        extra_claims={"email": "user@example.com"},
    )
    payload = decode_access_token(token)
    assert payload["sub"] == "42"
    assert payload["email"] == "user@example.com"
    assert "exp" in payload


def test_jwt_expired_token_rejected() -> None:
    token = create_access_token(
        subject="42",
        expires_delta=timedelta(seconds=-5),
    )
    with pytest.raises(ValueError, match="Invalid or expired"):
        decode_access_token(token)


def test_jwt_tampered_token_rejected() -> None:
    token = create_access_token(subject="42")
    with pytest.raises(ValueError, match="Invalid or expired"):
        decode_access_token(f"{token}tampered")

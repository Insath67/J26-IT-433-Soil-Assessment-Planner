from datetime import datetime, timezone
from uuid import uuid4

from bson import ObjectId
from fastapi import HTTPException, status
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.database import get_auth_sessions_collection, get_users_collection
from app.features.auth.schemas import (
    AuthTokenResponse,
    LoginRequest,
    RegisterRequest,
    UserResponse,
    UserRole,
)
from app.features.auth.security import (
    ACCESS_TOKEN_SECONDS,
    hash_password,
    hash_refresh_token,
    make_access_token,
    new_refresh_token,
    refresh_expiry,
    verify_password,
)


def _public_user(document: dict) -> UserResponse:
    return UserResponse(
        id=str(document["_id"]),
        email=document["email"],
        role=document["role"],
        created_at=document["created_at"],
    )


def register_user(request: RegisterRequest) -> UserResponse:
    document = {
        "email": str(request.email).strip().lower(),
        "password_hash": hash_password(request.password),
        "role": UserRole.USER.value,
        "status": "active",
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }
    try:
        inserted = get_users_collection().insert_one(document)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None
    document["_id"] = inserted.inserted_id
    return _public_user(document)


def _new_session(user_id: ObjectId, family_id: str, token: str) -> None:
    get_auth_sessions_collection().insert_one(
        {
            "user_id": user_id,
            "family_id": family_id,
            "token_hash": hash_refresh_token(token),
            "status": "active",
            "created_at": datetime.now(timezone.utc),
            "expires_at": refresh_expiry(),
        }
    )


def _issue_tokens(user: dict, family_id: str | None = None) -> tuple[AuthTokenResponse, str]:
    refresh_token = new_refresh_token()
    session_family = family_id or str(uuid4())
    _new_session(user["_id"], session_family, refresh_token)
    return (
        AuthTokenResponse(
            access_token=make_access_token(str(user["_id"]), session_family),
            expires_in=ACCESS_TOKEN_SECONDS,
            user=_public_user(user),
        ),
        refresh_token,
    )


def login(request: LoginRequest) -> tuple[AuthTokenResponse, str]:
    email = str(request.email).strip().lower()
    user = get_users_collection().find_one({"email": email})
    if (
        user is None
        or user.get("status") != "active"
        or not verify_password(request.password, user["password_hash"])
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email or password is incorrect.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _issue_tokens(user)


def refresh(refresh_token: str) -> tuple[AuthTokenResponse, str]:
    sessions = get_auth_sessions_collection()
    token_hash = hash_refresh_token(refresh_token)
    now = datetime.now(timezone.utc)
    replacement = new_refresh_token()
    old_session = sessions.find_one_and_update(
        {
            "token_hash": token_hash,
            "status": "active",
            "expires_at": {"$gt": now},
        },
        {
            "$set": {
                "status": "rotated",
                "rotated_at": now,
                "replaced_by": hash_refresh_token(replacement),
            }
        },
        return_document=ReturnDocument.AFTER,
    )

    if old_session is None:
        previous = sessions.find_one({"token_hash": token_hash})
        if previous is not None and previous.get("status") == "rotated":
            sessions.update_many(
                {"family_id": previous["family_id"], "status": "active"},
                {"$set": {"status": "revoked", "revoked_at": now}},
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is invalid or expired. Please sign in again.",
        )

    user = get_users_collection().find_one(
        {"_id": old_session["user_id"], "status": "active"}
    )
    if user is None:
        sessions.update_many(
            {"family_id": old_session["family_id"], "status": "active"},
            {"$set": {"status": "revoked", "revoked_at": now}},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This account is unavailable. Please sign in again.",
        )

    _new_session(user["_id"], old_session["family_id"], replacement)
    return (
        AuthTokenResponse(
            access_token=make_access_token(
                str(user["_id"]), old_session["family_id"]
            ),
            expires_in=ACCESS_TOKEN_SECONDS,
            user=_public_user(user),
        ),
        replacement,
    )


def revoke_refresh_token(refresh_token: str | None) -> None:
    if not refresh_token:
        return

    sessions = get_auth_sessions_collection()
    session = sessions.find_one(
        {"token_hash": hash_refresh_token(refresh_token)}
    )
    if session is not None:
        sessions.update_many(
            {"family_id": session["family_id"], "status": {"$ne": "revoked"}},
            {
                "$set": {
                    "status": "revoked",
                    "revoked_at": datetime.now(timezone.utc),
                }
            },
        )


def get_active_user(user_id: str, family_id: str) -> UserResponse:
    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    now = datetime.now(timezone.utc)
    user = get_users_collection().find_one(
        {"_id": ObjectId(user_id), "status": "active"}
    )
    active_session = get_auth_sessions_collection().find_one(
        {
            "family_id": family_id,
            "status": "active",
            "expires_at": {"$gt": now},
        }
    )
    if user is None or active_session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session is no longer active. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _public_user(user)

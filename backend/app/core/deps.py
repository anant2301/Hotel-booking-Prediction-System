"""FastAPI authentication, RBAC, and hotel-scoping dependencies."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import jwt
from sqlalchemy.orm import Session, joinedload

from app.core.security import decode_access_token
from app.database import get_db
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

ROLE_SUPER_ADMIN = "super_admin"
ROLE_HOTEL_MANAGER = "hotel_manager"
ROLE_HOTEL_STAFF = "hotel_staff"
ROLE_DATA_ANALYST = "data_analyst"

ALL_ROLES = {
    ROLE_SUPER_ADMIN,
    ROLE_HOTEL_MANAGER,
    ROLE_HOTEL_STAFF,
    ROLE_DATA_ANALYST,
}


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        sub = payload.get("sub")
        if sub is None:
            raise credentials_exc
        user_id = int(sub)
    except (jwt.PyJWTError, ValueError, TypeError):
        raise credentials_exc

    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.assigned_hotel))
        .filter(User.id == user_id)
        .first()
    )
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """Dependency enforcing that the authenticated user holds one of the allowed roles."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        role_name = current_user.role.name if current_user.role else None
        if role_name not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied. Required role: {', '.join(allowed_roles)}.",
            )
        return current_user

    return _checker


def enforce_hotel_scope(user: User, hotel_id: int | None) -> None:
    """Verify hotel-level isolation for Hotel Manager and Hotel Staff accounts."""
    role_name = user.role.name if user.role else ""
    if role_name in {ROLE_SUPER_ADMIN, ROLE_DATA_ANALYST}:
        return
    if user.assigned_hotel_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is not assigned to a hotel. Contact an administrator.",
        )
    if hotel_id is not None and hotel_id != user.assigned_hotel_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to your assigned hotel only.",
        )


def resolve_scoped_hotel_id(user: User, requested_hotel_id: int | None) -> int | None:
    """Resolve effective hotel filter enforcing user assignment when applicable."""
    role_name = user.role.name if user.role else ""
    if role_name in {ROLE_SUPER_ADMIN, ROLE_DATA_ANALYST}:
        return requested_hotel_id
    if user.assigned_hotel_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is not assigned to a hotel.",
        )
    if requested_hotel_id is not None and requested_hotel_id != user.assigned_hotel_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to your assigned hotel only.",
        )
    return user.assigned_hotel_id

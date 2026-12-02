"""User and role management routes (Super Admin only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.v1.auth import _serialize_user
from app.core.deps import ROLE_SUPER_ADMIN, require_roles
from app.core.security import hash_password
from app.database import get_db
from app.models.hotel import Hotel
from app.models.user import Role, User
from app.schemas.auth import RoleOut, UserCreate, UserOut, UserUpdate
from app.services.audit_service import log_audit_event

router = APIRouter(tags=["Users & Roles"])


@router.get("/roles", response_model=list[RoleOut])
def list_roles(
    _: User = Depends(require_roles(ROLE_SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    return db.query(Role).order_by(Role.id).all()


@router.get("/users", response_model=list[UserOut])
def list_users(
    _: User = Depends(require_roles(ROLE_SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    users = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.assigned_hotel))
        .order_by(User.id.desc())
        .all()
    )
    return [_serialize_user(u) for u in users]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    admin: User = Depends(require_roles(ROLE_SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered.")

    role = db.query(Role).filter(Role.name == payload.role_name).first()
    if role is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid role '{payload.role_name}'.")

    if payload.assigned_hotel_id is not None:
        hotel = db.query(Hotel).filter(Hotel.id == payload.assigned_hotel_id).first()
        if hotel is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assigned hotel not found.")
    elif payload.role_name in {"hotel_manager", "hotel_staff"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hotel Manager and Hotel Staff accounts must be assigned to a hotel.",
        )

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role_id=role.id,
        assigned_hotel_id=payload.assigned_hotel_id,
        is_active=payload.is_active,
    )
    db.add(user)
    db.flush()
    log_audit_event(
        db,
        user_id=admin.id,
        action="create_user",
        entity_type="user",
        entity_id=user.id,
        details={"email": email, "role": role.name, "assigned_hotel_id": payload.assigned_hotel_id},
    )
    db.commit()
    db.refresh(user)
    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.assigned_hotel))
        .filter(User.id == user.id)
        .first()
    )
    return _serialize_user(user)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    admin: User = Depends(require_roles(ROLE_SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.assigned_hotel))
        .filter(User.id == user_id)
        .first()
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.role_name is not None:
        role = db.query(Role).filter(Role.name == payload.role_name).first()
        if role is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role.")
        user.role_id = role.id
    if "assigned_hotel_id" in payload.model_fields_set:
        if payload.assigned_hotel_id is not None:
            if not db.query(Hotel).filter(Hotel.id == payload.assigned_hotel_id).first():
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assigned hotel not found.")
        user.assigned_hotel_id = payload.assigned_hotel_id
    if payload.is_active is not None:
        if user.id == admin.id and not payload.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot deactivate your own account.")
        user.is_active = payload.is_active
    if payload.password:
        user.hashed_password = hash_password(payload.password)

    log_audit_event(
        db,
        user_id=admin.id,
        action="update_user",
        entity_type="user",
        entity_id=user.id,
        details=payload.model_dump(exclude_unset=True, exclude={"password"}),
    )
    db.commit()
    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.assigned_hotel))
        .filter(User.id == user.id)
        .first()
    )
    return _serialize_user(user)

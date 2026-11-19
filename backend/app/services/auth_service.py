from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.models.user import User
from app.schemas.auth import UserRegisterRequest, UserLoginRequest
from app.services.security import hash_password, verify_password, create_access_token


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """Retrieve a user by their email address."""
    stmt = select(User).where(User.email == email)
    return db.execute(stmt).scalar_one_or_none()


def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
    """Retrieve a user by their primary key id."""
    stmt = select(User).where(User.id == user_id)
    return db.execute(stmt).scalar_one_or_none()


def register_user(db: Session, request: UserRegisterRequest) -> User:
    """Register a new user after verifying email uniqueness and hashing the password."""
    # Check if user with this email already exists
    existing_user = get_user_by_email(db, request.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email already exists.",
        )

    # Hash the password securely
    hashed_pwd = hash_password(request.password)

    # Create new user record
    new_user = User(
        name=request.name.strip(),
        email=request.email.lower().strip(),
        password_hash=hashed_pwd,
        role=request.role or "developer",
        is_active=True,
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


def authenticate_user(db: Session, request: UserLoginRequest) -> tuple[User, str]:
    """
    Authenticate user with email and password.
    Returns (user, access_token) if valid.
    Raises HTTPException 401 for invalid credentials or 403 for inactive user.
    """
    user = get_user_by_email(db, request.email.lower().strip())
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not verify_password(request.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive. Please contact your administrator.",
        )

    # Generate JWT token
    token_payload = {
        "sub": user.email,
        "user_id": user.id,
        "role": user.role,
    }
    access_token = create_access_token(data=token_payload)

    return user, access_token

def get_or_create_demo_user(db: Session) -> tuple[User, str]:
    """Retrieve or instantly provision the demo admin user for ultra-fast 1-click access."""
    email = "admin@example.com"
    user = get_user_by_email(db, email)
    if not user:
        user = User(
            name="Lead Administrator",
            email=email,
            password_hash=hash_password("Password123!"),
            role="admin",
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    token_payload = {
        "sub": user.email,
        "user_id": user.id,
        "role": user.role,
    }
    access_token = create_access_token(data=token_payload)
    return user, access_token


def reset_user_password(db: Session, email: str, new_password: str) -> User:
    """Reset the password for a registered user."""
    user = get_user_by_email(db, email.lower().strip())
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found with this email address.",
        )
    user.password_hash = hash_password(new_password)
    db.commit()
    db.refresh(user)
    return user

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.user import User
from app.routers.deps import get_current_user
from app.schemas.auth import (
    PasswordResetRequest,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.auth_service import (
    authenticate_user,
    get_or_create_demo_user,
    register_user,
    reset_user_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    description="Registers a new user account with hashed password and checks for existing email.",
)
def register(
    request: UserRegisterRequest,
    db: Session = Depends(get_db),
):
    user = register_user(db, request)
    return user


@router.post(
    "/demo",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Fast 1-click demo login",
    description="Instantly authenticates or provisions the demo administrator in a single fast trip.",
)
def demo_login(
    db: Session = Depends(get_db),
):
    user, access_token = get_or_create_demo_user(db)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=user,
    )



@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="User login",
    description="Authenticates user credentials and issues a signed JWT access token.",
)
def login(
    request: UserLoginRequest,
    db: Session = Depends(get_db),
):
    user, access_token = authenticate_user(db, request)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=user,
    )

@router.post(
    "/forgot-password",
    status_code=status.HTTP_200_OK,
    summary="Reset user password",
    description="Resets password for a registered user account.",
)
def forgot_password(
    request: PasswordResetRequest,
    db: Session = Depends(get_db),
):
    reset_user_password(db, request.email, request.new_password)
    return {"message": "Password reset successfully. You can now sign in with your new password."}



@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current user",
    description="Protected endpoint that returns the profile of the authenticated user.",
)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user


@router.get(
    "/protected-test",
    status_code=status.HTTP_200_OK,
    summary="Test protected API",
    description="Verifies that the request has a valid Bearer token.",
)
def protected_test(
    current_user: User = Depends(get_current_user),
):
    return {
        "status": "success",
        "message": f"Hello {current_user.name}, you have accessed a protected endpoint!",
        "user_id": current_user.id,
        "email": current_user.email,
        "role": current_user.role,
    }

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import Organization, RevokedToken, User
from app.notifications.manager import send_email_notification
from app.schemas.schemas import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserResponse,
    VerifyEmailRequest,
)
from app.security.auth import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.security.dependencies import get_current_user, oauth2_scheme
from app.security.sanitizers import sanitize_text
from app.services.audit import record_audit_log

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    org_id = payload.organization_id
    if payload.organization_name and not org_id:
        existing_org = (
            db.query(Organization)
            .filter(Organization.organization_name.ilike(payload.organization_name.strip()))
            .first()
        )
        if existing_org:
            org_id = existing_org.id
        else:
            new_org = Organization(
                organization_name=sanitize_text(payload.organization_name),
                organization_type="institution",
                address="Pending address",
                city="Campus",
                contact_email=email,
            )
            db.add(new_org)
            db.commit()
            db.refresh(new_org)
            org_id = new_org.id

    verification_token = secrets.token_urlsafe(24)
    user = User(
        full_name=sanitize_text(payload.full_name),
        email=email,
        phone=sanitize_text(payload.phone) if payload.phone else None,
        password_hash=hash_password(payload.password),
        role=payload.role,
        organization_id=org_id,
        email_verified=False,
        verification_token=verification_token,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    send_email_notification(
        user.email,
        "[TraceBack AI] Verify your email address",
        f"Welcome to TraceBack AI, {user.full_name}! Your email verification code is: {verification_token}",
    )
    record_audit_log(
        db,
        action="user_registered",
        user_id=user.id,
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
    )

    token, _, _ = create_access_token(subject=user.id, role=user.role)
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Contact an administrator.",
        )

    token, _, _ = create_access_token(subject=user.id, role=user.role)
    record_audit_log(
        db,
        action="user_login",
        user_id=user.id,
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/logout")
def logout(
    token: str = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    payload = decode_access_token(token)
    if payload and payload.get("jti"):
        jti = payload["jti"]
        if not db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
            exp_ts = payload.get("exp")
            expires_at = (
                datetime.fromtimestamp(exp_ts, tz=timezone.utc)
                if exp_ts
                else datetime.now(timezone.utc) + timedelta(days=1)
            )
            db.add(RevokedToken(jti=jti, expires_at=expires_at))
            db.commit()
    return {"message": "Successfully logged out."}


@router.post("/verify-email")
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.verification_token == payload.token).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification token.")
    user.email_verified = True
    user.verification_token = None
    db.commit()
    return {"message": "Email verified successfully."}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if user:
        reset_token = secrets.token_urlsafe(24)
        user.reset_token = reset_token
        user.reset_token_expires = datetime.now(timezone.utc) + timedelta(hours=1)
        db.commit()
        send_email_notification(
            user.email,
            "[TraceBack AI] Password Reset Request",
            f"Use this reset token within 1 hour: {reset_token}",
        )
    return {"message": "If an account exists for that email, reset instructions have been sent."}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.reset_token == payload.token).first()
    if not user or not user.reset_token_expires:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token.")
    exp = user.reset_token_expires
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token has expired.")
    user.password_hash = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires = None
    db.commit()
    return {"message": "Password reset successfully."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.put("/me", response_model=UserResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = sanitize_text(payload.full_name)
    if payload.phone is not None:
        current_user.phone = sanitize_text(payload.phone)
    if payload.organization_id is not None:
        current_user.organization_id = payload.organization_id or None
    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.post("/request-deletion")
def request_account_deletion(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.deletion_requested = True
    db.commit()
    record_audit_log(
        db,
        action="account_deletion_requested",
        user_id=current_user.id,
        resource_type="user",
        resource_id=current_user.id,
    )
    return {"message": "Account deletion request recorded and queued for compliance review."}

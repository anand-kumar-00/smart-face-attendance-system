from datetime import datetime, timedelta, timezone
from secrets import token_hex

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.errors import DuplicateKeyError
from app.core.config import settings
from app.core.database import mongo
from app.middleware.csrf import (
    AUTH_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    csrf_signature_is_valid,
    set_csrf_cookie,
)
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])
bearer_scheme = HTTPBearer(auto_error=False)


def create_access_token(user_id: str, role: str, token_version: int = 0) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_access_token_minutes)
    payload = {"sub": user_id, "role": role, "ver": token_version, "exp": expires, "jti": token_hex(16)}
    return jwt.encode(payload, settings.jwt_signing_secret, algorithm="HS256")


def set_access_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        max_age=settings.jwt_access_token_minutes * 60,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        path=settings.api_prefix.rstrip("/"),
    )


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    # An explicit Authorization header selects the legacy/API-client credential.
    # Browser requests omit it and authenticate with the HttpOnly session cookie.
    token = credentials.credentials if credentials is not None else request.cookies.get(AUTH_COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = jwt.decode(
            token,
            settings.jwt_signing_secret,
            algorithms=["HS256"],
            options={"require": ["sub", "exp", "role", "ver"]},
        )
        user_id = payload.get("sub")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    token_role = payload.get("role")
    token_version = payload.get("ver")
    if (
        not isinstance(user_id, str)
        or token_role not in ("admin", "staff")
        or type(token_version) is not int
        or token_version < 0
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    user = await mongo.database["users"].find_one({"id": user_id})
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    if token_version != user.get("token_version", 0) or token_role != user.get("role"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    return user


async def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """Require the role loaded from the current database user record."""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator access required")
    return current_user


async def require_staff(current_user: dict = Depends(get_current_user)) -> dict:
    """Require a staff account for attendance operations."""
    if current_user.get("role") != "staff":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Staff access required")
    return current_user


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, response: Response) -> AuthResponse:
    email = str(body.email).strip().lower()
    user_id = token_hex(16)
    user = {
        "id": user_id,
        "name": body.name.strip(),
        "email": email,
        "role": "staff",
        "password_hash": bcrypt.hashpw(body.password.encode("utf-8"), bcrypt.gensalt()).decode("ascii"),
        "token_version": 0,
        "created_at": datetime.now(timezone.utc),
    }
    try:
        await mongo.database["users"].insert_one(user)
    except DuplicateKeyError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="An account with this email already exists") from error
    token = create_access_token(user_id, "staff", 0)
    set_access_cookie(response, token)
    return AuthResponse(user=UserResponse(id=user_id, name=user["name"], email=email, role="staff"))


@router.post("/login", response_model=AuthResponse)
async def login(body: LoginRequest, response: Response) -> AuthResponse:
    email = str(body.email).strip().lower()
    user = await mongo.database["users"].find_one({"email": email})
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    try:
        valid = bcrypt.checkpw(
            body.password.encode("utf-8"),
            user["password_hash"].encode("ascii"),
        )
    except (AttributeError, KeyError, TypeError, ValueError):
        valid = False
    if not valid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if user.get("role") not in ("admin", "staff") or not isinstance(user.get("id"), str):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token_version = user.get("token_version", 0)
    if type(token_version) is not int or token_version < 0:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(user["id"], user["role"], token_version)
    set_access_cookie(response, token)
    return AuthResponse(user=UserResponse(
        id=user["id"],
        name=user["name"],
        email=user["email"],
        role=user["role"],
    ))


@router.get("/csrf")
async def csrf_token(request: Request, response: Response) -> dict[str, str]:
    existing = request.cookies.get(CSRF_COOKIE_NAME, "")
    if csrf_signature_is_valid(existing):
        return {"csrf_token": existing}
    return {"csrf_token": set_csrf_cookie(response)}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> Response:
    response.delete_cookie(
        key=AUTH_COOKIE_NAME,
        path=settings.api_prefix.rstrip("/"),
        secure=settings.app_env == "production",
        httponly=True,
        samesite="lax",
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserResponse)
async def me(current_user: dict = Depends(get_current_user)) -> UserResponse:
    return UserResponse(
        id=current_user["id"],
        name=current_user["name"],
        email=current_user["email"],
        role=current_user["role"],
    )

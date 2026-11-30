from datetime import datetime, timedelta, timezone
from secrets import token_hex

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.core.config import settings
from app.core.database import mongo
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])
bearer_scheme = HTTPBearer(auto_error=False)


def create_access_token(user_id: str, role: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_access_token_minutes)
    payload = {"sub": user_id, "role": role, "exp": expires, "jti": token_hex(16)}
    return jwt.encode(payload, settings.jwt_signing_secret, algorithm="HS256")


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = jwt.decode(credentials.credentials, settings.jwt_signing_secret, algorithms=["HS256"])
        user_id = payload.get("sub")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    user = await mongo.database["users"].find_one({"id": user_id})
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest) -> AuthResponse:
    users = mongo.database["users"]
    if await users.find_one({}, {"_id": 1}):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Initial registration is closed. Contact the system administrator.",
        )
    email = str(request.email).strip().lower()
    user_id = token_hex(16)
    password_hash = bcrypt.hashpw(request.password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")
    user = {
        "id": user_id,
        "name": request.name.strip(),
        "email": email,
        "role": "admin",
        "password_hash": password_hash,
        "created_at": datetime.now(timezone.utc),
    }
    locks = mongo.database["system_locks"]
    try:
        await locks.insert_one({"_id": "initial-admin-registration"})
    except DuplicateKeyError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Initial registration is closed. Contact the system administrator.",
        ) from error
    try:
        await users.insert_one(user)
    except DuplicateKeyError as error:
        await locks.delete_one({"_id": "initial-admin-registration"})
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        ) from error
    except PyMongoError:
        await locks.delete_one({"_id": "initial-admin-registration"})
        raise
    token = create_access_token(user_id, "admin")
    return AuthResponse(
        access_token=token,
        user=UserResponse(id=user_id, name=user["name"], email=email, role="admin"),
    )


@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest) -> AuthResponse:
    email = str(request.email).strip().lower()
    user = await mongo.database["users"].find_one({"email": email})
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    try:
        valid = bcrypt.checkpw(
            request.password.encode("utf-8"),
            user["password_hash"].encode("ascii"),
        )
    except (KeyError, ValueError):
        valid = False
    if not valid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(user["id"], user["role"])
    return AuthResponse(
        access_token=token,
        user=UserResponse(
            id=user["id"],
            name=user["name"],
            email=user["email"],
            role=user["role"],
        ),
    )


@router.get("/me", response_model=UserResponse)
async def me(current_user: dict = Depends(get_current_user)) -> UserResponse:
    return UserResponse(
        id=current_user["id"],
        name=current_user["name"],
        email=current_user["email"],
        role=current_user["role"],
    )

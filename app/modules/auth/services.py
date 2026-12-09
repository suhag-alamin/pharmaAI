import asyncio
import uuid
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException, status
from jose import JWTError, jwt
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.modules.auth.models import User
from app.modules.auth.repositories import UserRepository
from app.modules.auth.schemas import LoginRequest, RegisterRequest, TokenResponse

JWT_ALGORITHM = "HS256"
INVALID_CREDENTIALS_MESSAGE = "Invalid email or password"

password_hasher = PasswordHasher()
# Verified against when the email is unknown, so response time doesn't reveal which emails exist
DUMMY_PASSWORD_HASH = password_hasher.hash("dummy-password-for-timing")


class AuthService:
    def __init__(self, repository: UserRepository) -> None:
        self.repository = repository

    async def register(self, payload: RegisterRequest, current_user: User | None) -> User:
        role = payload.role
        if await self.repository.count_users() == 0:
            role = "admin"
        else:
            self._ensure_admin(current_user)

        if await self.repository.get_by_email(payload.email):
            raise self._duplicate_email_error()

        password_hash = await asyncio.to_thread(password_hasher.hash, payload.password)
        try:
            return await self.repository.create_user(
                email=payload.email, name=payload.name, password_hash=password_hash, role=role
            )
        except IntegrityError:
            await self.repository.session.rollback()
            raise self._duplicate_email_error()

    async def login(self, payload: LoginRequest) -> TokenResponse:
        user_record = await self.repository.get_by_email(payload.email)
        stored_hash = user_record.password_hash if user_record else DUMMY_PASSWORD_HASH
        password_matches = await asyncio.to_thread(
            self._verify_password, stored_hash, payload.password
        )
        if user_record is None or not password_matches:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID_CREDENTIALS_MESSAGE)
        return TokenResponse(access_token=self._create_access_token(user_record))

    async def get_current_user(self, token: str) -> User:
        unauthorized_error = HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Your session is invalid or has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
        try:
            claims = jwt.decode(token, settings.jwt_secret, algorithms=[JWT_ALGORITHM])
            user_id = uuid.UUID(claims["sub"])
        except (JWTError, KeyError, ValueError):
            raise unauthorized_error

        user_record = await self.repository.get_by_id(user_id)
        if user_record is None:
            raise unauthorized_error
        return user_record

    @staticmethod
    def _ensure_admin(current_user: User | None) -> None:
        if current_user is None:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                "Please log in as an admin to create new accounts.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if current_user.role != "admin":
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")

    @staticmethod
    def _duplicate_email_error() -> HTTPException:
        return HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")

    @staticmethod
    def _verify_password(stored_hash: str, password: str) -> bool:
        try:
            return password_hasher.verify(stored_hash, password)
        except (VerificationError, InvalidHashError):
            return False

    @staticmethod
    def _create_access_token(user_record: User) -> str:
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expiry_minutes)
        claims = {"sub": str(user_record.id), "role": user_record.role, "exp": expires_at}
        return jwt.encode(claims, settings.jwt_secret, algorithm=JWT_ALGORITHM)

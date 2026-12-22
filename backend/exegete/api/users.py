import uuid
from typing import Optional

from exegete.comms.mailgun import forgot_password_email, registration_email
from exegete.settings import settings
from fastapi import Depends, HTTPException, Request
from fastapi_users import (
    BaseUserManager,
    FastAPIUsers,
    InvalidPasswordException,
    UUIDIDMixin,
)
from fastapi_users.authentication import (
    AuthenticationBackend,
    BearerTransport,
    JWTStrategy,
)
from fastapi_users.db import SQLAlchemyUserDatabase

from .db import User, get_user_db
from .login_limit import clear_login_attempts, login_allowed
from .session import PasswordBoundJWTStrategy

# the frontend's registration and password reset forms have the same minimum
MIN_PASSWORD_LENGTH = 8


class UserManager(UUIDIDMixin, BaseUserManager[User, uuid.UUID]):
    reset_password_token_secret = settings.token_secret
    verification_token_secret = settings.token_secret

    async def validate_password(self, password: str, user) -> None:
        # called whenever a password is set: registration, reset and account update
        if len(password) < MIN_PASSWORD_LENGTH:
            raise InvalidPasswordException(
                reason=f"Password should be at least {MIN_PASSWORD_LENGTH} characters"
            )

    async def authenticate(self, credentials) -> Optional[User]:
        if not await login_allowed(credentials.username):
            raise HTTPException(429, "Too many login attempts, please try again later")
        user = await super().authenticate(credentials)
        if user is not None:
            await clear_login_attempts(credentials.username)
        return user

    async def on_after_reset_password(
        self, user: User, request: Optional[Request] = None
    ):
        # so that someone locked out by another person's attempts has a way back in
        await clear_login_attempts(user.email)

    async def on_after_register(self, user: User, request: Optional[Request] = None):
        # we send the verification email via the after_request_verify hook
        pass

    async def on_after_forgot_password(
        self, user: User, token: str, request: Optional[Request] = None
    ):
        await forgot_password_email(user, token)

    async def on_after_request_verify(
        self, user: User, token: str, request: Optional[Request] = None
    ):
        await registration_email(user, token)


def get_user_manager(user_db: SQLAlchemyUserDatabase = Depends(get_user_db)):
    yield UserManager(user_db)


bearer_transport = BearerTransport(tokenUrl="auth/jwt/login")


def get_jwt_strategy() -> JWTStrategy:
    return PasswordBoundJWTStrategy(
        secret=settings.token_secret,
        lifetime_seconds=60 * 60 * 24 * 30,  # 30 days
    )


auth_backend = AuthenticationBackend(
    name="jwt",
    transport=bearer_transport,
    get_strategy=get_jwt_strategy,
)


fastapi_users = FastAPIUsers[User, uuid.UUID](get_user_manager, [auth_backend])
current_user = fastapi_users.current_user()

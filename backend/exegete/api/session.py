import hashlib
import hmac

import jwt
from fastapi_users.authentication import JWTStrategy
from fastapi_users.jwt import decode_jwt, generate_jwt


class PasswordBoundJWTStrategy(JWTStrategy):
    """
    session tokens which stop working when the user's password changes.

    each token carries a fingerprint of the user's password hash, which has to match the
    user's current one. The fingerprint is keyed with our secret, so it says nothing about
    the hash to someone holding the token.
    """

    def _fingerprint(self, user) -> str:
        return hmac.new(
            self.secret.encode("utf8"),
            b"session:" + user.hashed_password.encode("utf8"),
            hashlib.sha256,
        ).hexdigest()

    async def write_token(self, user) -> str:
        data = {
            "sub": str(user.id),
            "aud": self.token_audience,
            "password_fgpt": self._fingerprint(user),
        }
        return generate_jwt(
            data, self.encode_key, self.lifetime_seconds, algorithm=self.algorithm
        )

    async def read_token(self, token, user_manager):
        # checks the signature, audience and expiry, and looks up the user
        user = await super().read_token(token, user_manager)
        if user is None:
            return None
        try:
            data = decode_jwt(
                token, self.decode_key, self.token_audience, algorithms=[self.algorithm]
            )
        except jwt.PyJWTError:
            return None
        fingerprint = str(data.get("password_fgpt", ""))
        if not hmac.compare_digest(
            fingerprint.encode("utf8"), self._fingerprint(user).encode("utf8")
        ):
            return None
        return user

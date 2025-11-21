# src/nettle_api/api/auth.py

import os
from functools import lru_cache
from typing import Annotated, TypedDict

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from pydantic import BaseModel

# ========== Environment ====================

AUTH0_DOMAIN: str = os.getenv("AUTH0_DOMAIN", "").rstrip("/")
AUTH0_AUDIENCE = os.getenv("AUTH0_AUDIENCE", "").strip()

if not AUTH0_DOMAIN:
    raise RuntimeError("Missing AUTH0_DOMAIN environment variable.")

ISSUER = f"https://{AUTH0_DOMAIN}/"
JWKS_URL = f"{ISSUER}.well-known/jwks.json"

# from nettle_api.settings import Auth0Secrets, Settings
# AUTH0_DOMAIN: str
# def init(s: Auth0Secrets):
#     global AUTH0_DOMAIN
#     AUTH0_DOMAIN = s.domain


# ========== Globals ====================

bearer = HTTPBearer(auto_error=True)


# ========== Schemas ====================


class UserClaims(TypedDict, total=False):
    sub: str  # Auth0 user id, like "auth0|abc123"
    email: str
    name: str
    nickname: str
    picture: str
    aud: str | list[str]
    iss: str


# ========== Helpers ====================


@lru_cache
def _jwks_client() -> PyJWKClient:
    return PyJWKClient(JWKS_URL)


def _decode_jwt(token: str) -> UserClaims:
    """Decode an Auth0 RS256 JWT using JWKS."""
    try:
        header = jwt.get_unverified_header(token)
    except jwt.DecodeError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token header",
        )

    alg = header.get("alg")

    if alg != "RS256":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Unsupported alg: {alg}",
        )

    try:
        signing_key = _jwks_client().get_signing_key_from_jwt(token).key
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Unable to get signing key: {e}",
        )

    try:
        res = jwt.decode(
            token,
            signing_key,
            algorithms=["RS256"],
            audience=AUTH0_AUDIENCE,
            issuer=ISSUER,
            options={"require": ["exp", "iat"], "verify_signature": True},
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired",
        )
    except jwt.InvalidAudienceError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid audience",
        )
    except jwt.InvalidIssuerError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid issuer",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {e}",
        )

    assert isinstance(res, dict), "Assuming return type is dict"
    return UserClaims(**res)  # type: ignore[typeddict-item]


def verify_jwt(cred: HTTPAuthorizationCredentials = Depends(bearer)) -> UserClaims:
    if cred.scheme.lower() != "bearer":
        print("Failed authentication: Missing Bearer token")  # TODO: logging
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer token",
        )
    try:
        return _decode_jwt(cred.credentials)
    except Exception as e:
        print(f"Failed authentication: {e}")
        raise e


CurrentUserClaims = Annotated[UserClaims, Depends(verify_jwt)]

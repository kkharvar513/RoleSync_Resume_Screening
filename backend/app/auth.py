from uuid import UUID

import jwt
from fastapi import HTTPException, Request, status
from jwt.exceptions import PyJWKClientConnectionError

from app.config import settings


def authenticated_user_id(request: Request) -> UUID:
    authorization = request.headers.get("authorization", "")
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "UNAUTHENTICATED",
                "message": "A bearer token is required",
            },
        )

    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "UNAUTHENTICATED",
                "message": "A bearer token is required",
            },
        )

    issuer = f"{settings.supabase_url.rstrip('/')}/auth/v1" if settings.supabase_url else ""
    if not issuer:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "AUTH_NOT_CONFIGURED",
                "message": "Supabase authentication is not configured",
            },
        )

    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") == "HS256" and settings.supabase_jwt_secret:
            claims = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience="authenticated",
                issuer=issuer,
            )
        elif header.get("alg") in {"ES256", "RS256"}:
            jwks = jwt.PyJWKClient(f"{issuer}/.well-known/jwks.json")
            signing_key = jwks.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["ES256", "RS256"],
                audience="authenticated",
                issuer=issuer,
            )
        else:
            raise jwt.InvalidAlgorithmError("Unsupported signing algorithm")
    except PyJWKClientConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "AUTH_PROVIDER_UNAVAILABLE",
                "message": "Supabase authentication is unavailable",
            },
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "INVALID_TOKEN",
                "message": "The bearer token is invalid or expired",
            },
        ) from exc

    try:
        return UUID(claims["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "INVALID_TOKEN",
                "message": "The bearer token does not identify a valid user",
            },
        ) from exc

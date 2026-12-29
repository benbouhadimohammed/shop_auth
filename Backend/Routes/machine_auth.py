import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import bcrypt
from fastapi import APIRouter, Depends, Form, Header, HTTPException, Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from jose import JWTError, jwt
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import AuthLog, MachineClient, get_db
from middleware.authentification import verify_api_key

router = APIRouter(tags=["auth-machine"])
basic = HTTPBasic(auto_error=False)

ISSUER = "auth-service"
AUDIENCE = "api-bigdata"
TOKEN_LIFETIME_SECONDS = 15 * 60
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION = timedelta(minutes=15)


def _read_key(pem_variable: str, file_variable: str) -> bytes:
    pem = os.getenv(pem_variable)
    if pem:
        return pem.replace("\\n", "\n").encode("utf-8")

    key_file = os.getenv(file_variable)
    if key_file:
        return Path(key_file).expanduser().read_bytes()

    raise RuntimeError(f"{pem_variable} ou {file_variable} doit être configuré")


def _private_key() -> bytes:
    return _read_key("SERVICE_JWT_PRIVATE_KEY", "SERVICE_JWT_PRIVATE_KEY_FILE")


def _public_key() -> bytes:
    try:
        return _read_key("SERVICE_JWT_PUBLIC_KEY", "SERVICE_JWT_PUBLIC_KEY_FILE")
    except RuntimeError:
        from cryptography.hazmat.primitives import serialization

        private_key = serialization.load_pem_private_key(_private_key(), password=None)
        return private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )


def _log_auth(
    db: Session,
    request: Request,
    identity: Optional[str],
    method: str,
    success: bool,
    reason: Optional[str] = None,
) -> None:
    db.add(
        AuthLog(
            identity=identity,
            method=method,
            success=success,
            reason=reason,
            ip_address=request.client.host if request.client else None,
        )
    )


def _client_credentials_token(
    request: Request,
    grant_type: Optional[str],
    credentials: Optional[HTTPBasicCredentials],
    db: Session,
) -> dict:
    identity = credentials.username if credentials else None
    if grant_type != "client_credentials":
        _log_auth(db, request, identity, "client_credentials", False, "invalid_grant_type")
        db.commit()
        raise HTTPException(status_code=400, detail="unsupported_grant_type")

    if credentials is None:
        _log_auth(db, request, None, "client_credentials", False, "missing_credentials")
        db.commit()
        raise HTTPException(status_code=401, detail="invalid_client")

    client = (
        db.query(MachineClient)
        .filter(MachineClient.client_id == credentials.username)
        .with_for_update()
        .first()
    )
    now = datetime.now(timezone.utc)
    reason = None

    if client is None:
        reason = "unknown_client"
    elif not client.active:
        reason = "inactive_client"
    elif client.locked_until is not None:
        locked_until = client.locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            reason = "client_locked"

    password_matches = False
    if client is not None and reason is None:
        password_matches = bcrypt.checkpw(
            credentials.password.encode("utf-8")[:72],
            client.secret_hash.encode("utf-8"),
        )
        if not password_matches:
            client.failed_attempts += 1
            reason = "invalid_secret"
            if client.failed_attempts >= MAX_FAILED_ATTEMPTS:
                client.locked_until = now + LOCKOUT_DURATION

    if reason is not None:
        _log_auth(db, request, identity, "client_credentials", False, reason)
        db.commit()
        raise HTTPException(status_code=401, detail="invalid_client")

    client.failed_attempts = 0
    client.locked_until = None
    _log_auth(db, request, identity, "client_credentials", True)
    db.commit()

    payload = {
        "sub": client.client_id,
        "role": client.role,
        "iss": ISSUER,
        "aud": AUDIENCE,
        "exp": now + timedelta(seconds=TOKEN_LIFETIME_SECONDS),
    }
    return {
        "access_token": jwt.encode(payload, _private_key(), algorithm="RS256"),
        "token_type": "Bearer",
        "expires_in": TOKEN_LIFETIME_SECONDS,
    }


@router.post("/auth/token")
def issue_token(
    request: Request,
    grant_type: Optional[str] = Form(default=None),
    credentials: Optional[HTTPBasicCredentials] = Depends(basic),
    db: Session = Depends(get_db),
):
    return _client_credentials_token(request, grant_type, credentials, db)


def authenticate_data_request(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    x_api_key: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    if not authorization:
        return {"client": verify_api_key(request=request, x_api_key=x_api_key, db=db)}

    scheme, separator, token = authorization.partition(" ")
    identity = None
    try:
        if scheme.lower() != "bearer" or not separator or not token:
            raise JWTError("invalid authorization header")

        claims = jwt.decode(
            token,
            _public_key(),
            algorithms=["RS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
        )
        identity = claims.get("sub")
        if (
            not isinstance(identity, str)
            or not identity
            or not isinstance(claims.get("role"), str)
            or not claims["role"]
            or not isinstance(claims.get("exp"), (int, float))
        ):
            raise JWTError("required claims are missing")
    except (JWTError, OSError, ValueError, TypeError) as error:
        _log_auth(db, request, identity, "jwt", False, "invalid_or_expired_token")
        db.commit()
        raise HTTPException(status_code=401, detail="invalid or expired token") from error

    _log_auth(db, request, identity, "jwt", True)
    db.commit()
    return claims


@router.get("/api/data")
def sales_data(
    auth: dict = Depends(authenticate_data_request),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        text(
            """
            SELECT o.id, p.name AS produit, i.quantity AS quantite,
                   i.unit_price AS prix
            FROM orders o
            JOIN order_items i ON i.order_id = o.id
            JOIN products p ON p.id = i.product_id
            WHERE o.status IN ('paid', 'delivered')
            ORDER BY o.id, p.name
            """
        )
    ).mappings().all()
    return [
        {
            "id": row["id"],
            "produit": row["produit"],
            "quantite": row["quantite"],
            "prix": float(row["prix"]),
        }
        for row in rows
    ]

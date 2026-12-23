import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
import pyotp
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from slowapi import Limiter
from slowapi.util import get_remote_address

auth_router = APIRouter(prefix="/auth", tags=["auth-web"])
bearer = HTTPBearer(auto_error=False)
limiter = Limiter(key_func=get_remote_address)

JWT_SECRET = os.getenv("WEB_JWT_SECRET", "change-moi-en-prod")
JWT_ALG = "HS256"
ISSUER = "auth-web"

# Bouchon mémoire pour tests locaux (à remplacer par PostgreSQL / SQLAlchemy)
USERS_DB: dict[str, dict] = {}


class LoginRequest(BaseModel):
    email: str
    password: str


class TotpVerifyRequest(BaseModel):
    pre_auth_token: str
    code: str


def hash_password(password: str) -> str:
    return bcrypt.hashpw(
        password.encode("utf-8")[:72], bcrypt.gensalt(rounds=12)
    ).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(
        password.encode("utf-8")[:72], password_hash.encode("utf-8")
    )


def create_token(payload: dict, minutes: int) -> str:
    data = {
        **payload,
        "iss": ISSUER,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=minutes),
    }
    return jwt.encode(data, JWT_SECRET, algorithm=JWT_ALG)


@auth_router.post("/register-test")
def register_test(payload: LoginRequest):
    email = payload.email.strip().lower()
    if email in USERS_DB:
        raise HTTPException(status_code=409, detail="utilisateur déjà existant")
    secret = pyotp.random_base32()
    USERS_DB[email] = {
        "email": email,
        "role": "analyst",
        "password_hash": hash_password(payload.password),
        "totp_secret": secret,
        "totp_enabled": False,
    }
    uri = pyotp.totp.TOTP(secret).provisioning_uri(
        name=email, issuer_name="SalesDashboard"
    )
    return {"email": email, "provisioning_uri": uri}


@auth_router.post("/login")
@limiter.limit("5/minute")
def login(request: Request, payload: LoginRequest):
    email = payload.email.strip().lower()
    user = USERS_DB.get(email)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="identifiants invalides")

    pre_token = create_token(
        {"sub": user["email"], "role": user["role"], "scope": "2fa_pending"},
        minutes=5,
    )
    return {
        "mfa_required": True,
        "totp_enabled": user["totp_enabled"],
        "pre_auth_token": pre_token,
        "token_type": "Bearer",
    }


@auth_router.post("/2fa/verify")
@limiter.limit("5/minute")
def verify_2fa(request: Request, payload: TotpVerifyRequest):
    try:
        claims = jwt.decode(
            payload.pre_auth_token, JWT_SECRET, algorithms=[JWT_ALG], issuer=ISSUER
        )
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="token temporaire invalide ou expiré")

    if claims.get("scope") != "2fa_pending":
        raise HTTPException(status_code=403, detail="scope invalide")

    user = USERS_DB.get(claims["sub"])
    if not user:
        raise HTTPException(status_code=401, detail="utilisateur introuvable")

    code = payload.code.strip()
    if not (code.isdigit() and len(code) == 6):
        raise HTTPException(status_code=400, detail="code TOTP à 6 chiffres requis")

    totp = pyotp.TOTP(user["totp_secret"])
    if not totp.verify(code, valid_window=1):
        raise HTTPException(status_code=401, detail="code TOTP invalide")

    user["totp_enabled"] = True
    access_token = create_token(
        {"sub": user["email"], "role": user["role"], "scope": "analyst_session"},
        minutes=60,
    )
    return {"access_token": access_token, "token_type": "Bearer", "expires_in": 3600}


def require_analyst(cred: HTTPAuthorizationCredentials = Depends(bearer)):
    if cred is None:
        raise HTTPException(status_code=401, detail="authentification requise")
    try:
        claims = jwt.decode(
            cred.credentials, JWT_SECRET, algorithms=[JWT_ALG], issuer=ISSUER
        )
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="session invalide ou expirée")
    if claims.get("scope") != "analyst_session":
        raise HTTPException(status_code=403, detail="accès réservé à l'analyste")
    return claims
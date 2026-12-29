import base64
import hashlib
import hmac
import io
import os
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
import pyotp
import qrcode
from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from qrcode.image.svg import SvgPathImage
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import User, get_db

auth_router = APIRouter(prefix="/auth", tags=["auth-web"])
bearer = HTTPBearer(auto_error=False)
limiter = Limiter(key_func=get_remote_address)


def lire_secret(nom: str) -> str:
    valeur = os.getenv(nom)
    if not valeur:
        raise RuntimeError(f"{nom} manquant dans .env : lancez d'abord  python installer.py")
    return valeur


JWT_SECRET = lire_secret("WEB_JWT_SECRET")
JWT_ALG = "HS256"
ISSUER = "auth-web"

# Chiffre les secrets TOTP en base (contrairement au mot de passe, il faut pouvoir les relire)
coffre = Fernet(
    base64.urlsafe_b64encode(hashlib.sha256(lire_secret("TOTP_ENC_KEY").encode()).digest())
)


class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    email: str = Field(max_length=50, pattern=r"^[^@\s]+@[^@\s]+$")
    password: str = Field(min_length=8, max_length=72)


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


def reponse_2fa(user: User) -> dict:
    """Mot de passe validé : on demande le code TOTP, sans donner accès aux données."""
    reponse = {
        "mfa_required": True,
        "totp_enabled": user.last_totp_step is not None,
        "pre_auth_token": create_token(
            {"sub": user.username, "role": user.role, "scope": "2fa_pending"}, minutes=5
        ),
        "token_type": "Bearer",
    }
    # Le QR code n'est montré que jusqu'au premier code valide, plus jamais ensuite
    if user.last_totp_step is None:
        secret = coffre.decrypt(user.totp_secret_enc.encode()).decode()
        uri = pyotp.TOTP(secret).provisioning_uri(name=user.username, issuer_name="ShopDZ")
        image = io.BytesIO()
        qrcode.make(uri, image_factory=SvgPathImage).save(image)
        reponse["qr_code"] = (
            "data:image/svg+xml;base64," + base64.b64encode(image.getvalue()).decode()
        )
        reponse["totp_secret"] = secret
    return reponse


@auth_router.post("/register", status_code=201)
@limiter.limit("5/minute")
def register(request: Request, payload: RegisterRequest, db: Session = Depends(get_db)):
    user = User(
        username=payload.email.strip().lower(),
        password_hash=hash_password(payload.password),
        totp_secret_enc=coffre.encrypt(pyotp.random_base32().encode()).decode(),
        role="analyst",  # jamais choisi par le client ; admin : voir donner_admin.py
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Un compte existe déjà avec cet e-mail.")
    return reponse_2fa(user)


@auth_router.post("/login")
@limiter.limit("5/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.username == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="identifiants invalides")
    return reponse_2fa(user)


@auth_router.post("/2fa/verify")
@limiter.limit("5/minute")
def verify_2fa(request: Request, payload: TotpVerifyRequest, db: Session = Depends(get_db)):
    try:
        claims = jwt.decode(
            payload.pre_auth_token, JWT_SECRET, algorithms=[JWT_ALG], issuer=ISSUER
        )
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="token temporaire invalide ou expiré")

    if claims.get("scope") != "2fa_pending":
        raise HTTPException(status_code=403, detail="scope invalide")

    user = db.query(User).filter(User.username == claims["sub"]).first()
    if not user:
        raise HTTPException(status_code=401, detail="utilisateur introuvable")

    code = payload.code.strip()
    if not (code.isdigit() and len(code) == 6):
        raise HTTPException(status_code=400, detail="code TOTP à 6 chiffres requis")

    totp = pyotp.TOTP(coffre.decrypt(user.totp_secret_enc.encode()).decode())
    pas_actuel = int(time.time()) // 30
    # Tolérance de ±30 s ; on retient le pas utilisé pour refuser un code déjà servi
    pas = next(
        (p for p in (pas_actuel - 1, pas_actuel, pas_actuel + 1)
         if hmac.compare_digest(totp.at(p * 30), code)),
        None,
    )
    if pas is None:
        raise HTTPException(status_code=401, detail="code TOTP invalide")
    if user.last_totp_step is not None and pas <= user.last_totp_step:
        raise HTTPException(status_code=401, detail="code déjà utilisé, attendez le suivant")

    user.last_totp_step = pas
    db.commit()
    access_token = create_token(
        {"sub": user.username, "role": user.role, "scope": "analyst_session"},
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
import hashlib
import os
from datetime import datetime, timezone

from fastapi import Depends, Header, HTTPException, Request
from jose import jwt, JWTError
from sqlalchemy.orm import Session

from database import ApiKey, AuthLog, get_db

SECRET_KEY = os.getenv("JWT_SECRET", "dev-secret-change-me")
ALGORITHM = "HS256"


def verify_jwt(authorization: str = Header(None)):

    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Missing token"
        )

    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Invalid authorization format"
        )

    token = authorization.split(" ", 1)[1]

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        return payload

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )


# ----- Partie Yasmine : clés API -----

def hacher(cle: str) -> str:
    return hashlib.sha256(cle.encode()).hexdigest()


def verify_api_key(
    request: Request, x_api_key: str = Header(None), db: Session = Depends(get_db)
):
    client, raison = None, "cle_absente"
    if x_api_key:
        client = db.query(ApiKey).filter(ApiKey.key_hash == hacher(x_api_key)).first()
        if client is None:
            raison = "cle_inconnue"
        elif client.revoked_at:
            raison = "cle_revoquee"
        elif client.expires_at <= datetime.now(timezone.utc):
            raison = "cle_expiree"
        else:
            raison = None

    nom = client.client_name if client else None
    db.add(AuthLog(identity=nom, method="api_key", success=raison is None, reason=raison,
                   ip_address=request.client.host))
    db.commit()

    if raison:
        raise HTTPException(status_code=401, detail="Invalid API Key")
    return nom
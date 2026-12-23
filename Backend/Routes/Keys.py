import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import ApiKey, get_db
from middleware.authentification import hacher, verify_api_key, verify_jwt

router = APIRouter()


def require_admin(user: dict = Depends(verify_jwt)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    return user


class NewKey(BaseModel):
    client_name: str = Field(min_length=1, max_length=100)
    days: int = Field(default=90, ge=1, le=365)


class Order(BaseModel):
    product: str = Field(min_length=1)
    quantity: int = Field(gt=0)
    price: float = Field(gt=0)


@router.post("/api-keys", status_code=201)
def create_api_key(payload: NewKey, user=Depends(require_admin), db: Session = Depends(get_db)):
    key = secrets.token_hex(32)
    row = ApiKey(
        client_name=payload.client_name,
        key_hash=hacher(key),
        expires_at=datetime.now(timezone.utc) + timedelta(days=payload.days),
    )
    db.add(row)
    db.commit()
    return {"id": row.id, "api_key": key}


@router.delete("/api-keys/{key_id}")
def revoke_api_key(key_id: int, user=Depends(require_admin), db: Session = Depends(get_db)):
    row = db.get(ApiKey, key_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Key not found")
    row.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Key revoked"}


# Route provisoire pour tester le script nocturne
@router.post("/orders", status_code=201)
def receive_order(order: Order, client: str = Depends(verify_api_key)):
    return {"client": client, "order": order}
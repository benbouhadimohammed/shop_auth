import secrets
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import ApiKey, get_db
from middleware.authentification import hacher, verify_api_key
from totp import require_analyst

router = APIRouter()


# require_analyst vérifie que la session a bien passé le mot de passe ET le code TOTP
def require_admin(user: dict = Depends(require_analyst)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Réservé à l'administrateur")
    return user


class NewKey(BaseModel):
    client_name: str = Field(min_length=1, max_length=100)
    days: int = Field(default=90, ge=1, le=365)


class OrderItem(BaseModel):
    product: str = Field(min_length=1, max_length=100)
    quantity: int = Field(gt=0, le=1000)


class Order(BaseModel):
    customer_id: int = Field(gt=0)
    payment_method: Literal["cash", "cib", "edahabia"]
    status: Literal["pending", "paid", "delivered", "cancelled"] = "pending"
    items: list[OrderItem] = Field(min_length=1, max_length=50)


@router.post("/admin/api-keys", status_code=201, tags=["Clés d'API"])
def create_api_key(payload: NewKey, user=Depends(require_admin), db: Session = Depends(get_db)):
    key = "sdz_" + secrets.token_urlsafe(32)
    row = ApiKey(
        client_name=payload.client_name,
        key_hash=hacher(key),
        expires_at=datetime.now(timezone.utc) + timedelta(days=payload.days),
    )
    db.add(row)
    db.commit()
    # La clé en clair n'est renvoyée qu'ici : la base ne garde que son empreinte
    return {"id": row.id, "api_key": key, "expires_at": row.expires_at}


@router.delete("/admin/api-keys/{key_id}", tags=["Clés d'API"])
def revoke_api_key(key_id: int, user=Depends(require_admin), db: Session = Depends(get_db)):
    row = db.get(ApiKey, key_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Clé introuvable")
    if row.revoked_at is None:
        row.revoked_at = datetime.now(timezone.utc)
        db.commit()
    return {"message": "Clé révoquée"}


@router.post("/api/orders/ingest", tags=["Script nocturne"])
def ingest_orders(
    orders: Annotated[list[Order], Body(min_length=1, max_length=1000)],
    client: str = Depends(verify_api_key),
    db: Session = Depends(get_db),
):
    noms = {item.product for order in orders for item in order.items}
    produits = {
        row["name"]: row
        for row in db.execute(
            text("SELECT id, name, price FROM products WHERE name = ANY(:noms)"),
            {"noms": list(noms)},
        ).mappings()
    }
    if noms - produits.keys():
        raise HTTPException(422, f"Produits inconnus : {', '.join(sorted(noms - produits.keys()))}")

    ids = {order.customer_id for order in orders}
    connus = set(
        db.execute(
            text("SELECT id FROM customers WHERE id = ANY(:ids)"), {"ids": list(ids)}
        ).scalars()
    )
    if ids - connus:
        raise HTTPException(422, f"Clients inconnus : {', '.join(map(str, sorted(ids - connus)))}")

    # Un seul commit à la fin : tout le lot est enregistré, ou rien
    for order in orders:
        order_id = db.execute(
            text(
                """INSERT INTO orders (customer_id, status, payment_method)
                   VALUES (:customer_id, :status, :payment_method) RETURNING id"""
            ),
            {
                "customer_id": order.customer_id,
                "status": order.status,
                "payment_method": order.payment_method,
            },
        ).scalar_one()
        quantites = Counter()
        for item in order.items:
            quantites[item.product] += item.quantity
        for nom, quantite in quantites.items():
            db.execute(
                text(
                    """INSERT INTO order_items (order_id, product_id, quantity, unit_price)
                       VALUES (:order_id, :product_id, :quantity, :unit_price)"""
                ),
                {
                    "order_id": order_id,
                    "product_id": produits[nom]["id"],
                    "quantity": quantite,
                    "unit_price": produits[nom]["price"],  # prix de la base, pas du script
                },
            )
    db.commit()
    return {"client": client, "inserted": len(orders)}
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import get_db
from totp import require_analyst

router = APIRouter(prefix="/sales", tags=["Sales"])


@router.get("/summary")
def sales_summary(
    user: dict = Depends(require_analyst), db: Session = Depends(get_db)
):
    row = db.execute(
        text(
            """
            SELECT COALESCE(SUM(order_total), 0) AS revenue,
                   COUNT(*) AS order_count,
                   COALESCE(AVG(order_total), 0) AS average_order
            FROM (
                SELECT o.id, SUM(i.quantity * i.unit_price) AS order_total
                FROM orders o
                JOIN order_items i ON i.order_id = o.id
                WHERE o.status IN ('paid', 'delivered')
                GROUP BY o.id
            ) paid_orders
            """
        )
    ).mappings().one()
    customers = db.execute(
        text(
            """
            SELECT COUNT(DISTINCT o.customer_id)
            FROM orders o
            WHERE o.status IN ('paid', 'delivered')
            """
        )
    ).scalar_one()

    return {
        "revenue": float(row["revenue"]),
        "order_count": row["order_count"],
        "average_order": float(row["average_order"]),
        "customer_count": customers,
    }


@router.get("/monthly")
def monthly_sales(
    user: dict = Depends(require_analyst), db: Session = Depends(get_db)
):
    rows = db.execute(
        text(
            """
            SELECT to_char(date_trunc('month', o.order_date), 'YYYY-MM') AS month,
                   SUM(i.quantity * i.unit_price) AS revenue
            FROM orders o
            JOIN order_items i ON i.order_id = o.id
            WHERE o.status IN ('paid', 'delivered')
              AND o.order_date >= date_trunc('month', now()) - INTERVAL '11 months'
            GROUP BY date_trunc('month', o.order_date)
            ORDER BY date_trunc('month', o.order_date)
            """
        )
    ).mappings().all()
    return [{"month": row["month"], "revenue": float(row["revenue"])} for row in rows]


@router.get("/top-products")
def top_products(
    user: dict = Depends(require_analyst), db: Session = Depends(get_db)
):
    rows = db.execute(
        text(
            """
            SELECT p.name, SUM(i.quantity) AS quantity,
                   SUM(i.quantity * i.unit_price) AS revenue
            FROM order_items i
            JOIN products p ON p.id = i.product_id
            JOIN orders o ON o.id = i.order_id
            WHERE o.status IN ('paid', 'delivered')
            GROUP BY p.name
            ORDER BY revenue DESC
            LIMIT 5
            """
        )
    ).mappings().all()
    return [
        {
            "name": row["name"],
            "quantity": row["quantity"],
            "revenue": float(row["revenue"]),
        }
        for row in rows
    ]


@router.get("/by-wilaya")
def sales_by_wilaya(
    user: dict = Depends(require_analyst), db: Session = Depends(get_db)
):
    rows = db.execute(
        text(
            """
            SELECT c.wilaya, SUM(i.quantity * i.unit_price) AS revenue
            FROM customers c
            JOIN orders o ON o.customer_id = c.id
            JOIN order_items i ON i.order_id = o.id
            WHERE o.status IN ('paid', 'delivered')
            GROUP BY c.wilaya
            ORDER BY revenue DESC
            LIMIT 8
            """
        )
    ).mappings().all()
    return [{"wilaya": row["wilaya"], "revenue": float(row["revenue"])} for row in rows]


@router.get("/recent-orders")
def recent_orders(
    user: dict = Depends(require_analyst), db: Session = Depends(get_db)
):
    rows = db.execute(
        text(
            """
            SELECT o.id, c.full_name AS customer, o.order_date, o.status,
                   COALESCE(SUM(i.quantity * i.unit_price), 0) AS total
            FROM orders o
            JOIN customers c ON c.id = o.customer_id
            LEFT JOIN order_items i ON i.order_id = o.id
            GROUP BY o.id, c.full_name
            ORDER BY o.order_date DESC
            LIMIT 8
            """
        )
    ).mappings().all()
    return [
        {
            "id": row["id"],
            "customer": row["customer"],
            "date": row["order_date"].isoformat(),
            "status": row["status"],
            "total": float(row["total"]),
        }
        for row in rows
    ]

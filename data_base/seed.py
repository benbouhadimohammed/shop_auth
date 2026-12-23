"""Génère des données fictives et les insère dans PostgreSQL.
Lancement : définir DATABASE_URL puis  python seed.py
"""
import os
import random
from datetime import datetime, timedelta, timezone

import psycopg

NB_CUSTOMERS = 500
NB_ORDERS = 5000

PRENOMS = ["Amine", "Sara", "Yacine", "Lina", "Karim", "Nour", "Walid", "Amel", "Riad", "Meriem"]
NOMS = ["Benali", "Haddad", "Mansouri", "Cherif", "Belkacem", "Saidi", "Ziani", "Hamidi", "Brahimi", "Toumi"]
WILAYAS = ["Alger", "Oran", "Constantine", "Blida", "Sétif", "Annaba", "Béjaïa", "Tizi Ouzou", "Ouargla", "Tlemcen"]
PRODUCTS = [
    ("Smartphone", "Électronique", 45000), ("Ordinateur portable", "Électronique", 95000),
    ("Casque audio", "Électronique", 4500), ("Clavier", "Informatique", 2500),
    ("Souris", "Informatique", 1200), ("Clé USB 64 Go", "Informatique", 1500),
    ("Cafetière", "Maison", 7800), ("Mixeur", "Maison", 6200),
    ("Baskets", "Mode", 8500), ("Veste", "Mode", 9900),
    ("Sac à dos", "Mode", 3500), ("Livre SQL", "Livres", 2200),
]


def main():
    # Le bloc "with" valide la transaction à la fin, ou l'annule en cas d'erreur
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
        cur.execute("TRUNCATE order_items, orders, products, customers RESTART IDENTITY")

        cur.executemany(
            "INSERT INTO products (name, category, price) VALUES (%s, %s, %s)", PRODUCTS
        )

        customers = [
            (f"{random.choice(PRENOMS)} {random.choice(NOMS)}", f"client{i}@example.com", random.choice(WILAYAS))
            for i in range(1, NB_CUSTOMERS + 1)
        ]
        cur.executemany(
            "INSERT INTO customers (full_name, email, wilaya) VALUES (%s, %s, %s)", customers
        )

        now = datetime.now(timezone.utc)
        for _ in range(NB_ORDERS):
            # environ 1 % de commandes anormales, pour la détection de fraude du job Spark
            suspect = random.random() < 0.01
            date = now - timedelta(seconds=random.randint(0, 365 * 24 * 3600))
            status = random.choices(
                ["delivered", "paid", "pending", "cancelled"], weights=[70, 15, 8, 7]
            )[0]

            cur.execute(
                """INSERT INTO orders (customer_id, order_date, status, payment_method)
                   VALUES (%s, %s, %s, %s) RETURNING id""",
                (random.randint(1, NB_CUSTOMERS), date, status,
                 random.choice(["cash", "cash", "cib", "edahabia"])),
            )
            order_id = cur.fetchone()[0]

            lines = []
            for product_id in random.sample(range(1, len(PRODUCTS) + 1), random.randint(1, 4)):
                quantity = random.randint(20, 50) if suspect else random.randint(1, 3)
                lines.append((order_id, product_id, quantity, PRODUCTS[product_id - 1][2]))
            cur.executemany("INSERT INTO order_items VALUES (%s, %s, %s, %s)", lines)

    print(f"OK : {NB_CUSTOMERS} clients, {len(PRODUCTS)} produits, {NB_ORDERS} commandes")


if __name__ == "__main__":
    main()

"""À lancer une fois par personne : complète .env et met la base à jour sans rien supprimer."""
import os
import secrets
import sys
from pathlib import Path

from dotenv import find_dotenv, set_key
from sqlalchemy import text

fichier_env = find_dotenv()
if not fichier_env:
    sys.exit("Fichier .env introuvable : copiez .env.example en .env et mettez votre DATABASE_URL")

from database import Base, engine  # noqa: E402  (lit DATABASE_URL dans .env)

for nom in ("WEB_JWT_SECRET", "TOTP_ENC_KEY"):
    if not os.getenv(nom):
        set_key(fichier_env, nom, secrets.token_hex(32))
        print(f"{nom} ajouté dans .env")

dossier_sql = Path(__file__).resolve().parent.parent / "data_base"
schema = (dossier_sql / "schema.sql").read_text(encoding="utf-8")
# On part du premier CREATE : le DROP du début de schema.sql n'est jamais exécuté
tables = schema[schema.index("CREATE TABLE"):]
for mot in ("TABLE", "INDEX"):
    tables = tables.replace(f"CREATE {mot} ", f"CREATE {mot} IF NOT EXISTS ")

Base.metadata.create_all(bind=engine)
with engine.begin() as connexion:
    connexion.exec_driver_sql(tables)
    for requete in (
        "ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS revoked_at TIMESTAMPTZ",
        "ALTER TABLE auth_logs ADD COLUMN IF NOT EXISTS reason VARCHAR(50)",
        "ALTER TABLE auth_logs ADD COLUMN IF NOT EXISTS ip_address INET",
    ):
        connexion.execute(text(requete))
    ventes_vides = not connexion.execute(
        text(
            """SELECT EXISTS (SELECT 1 FROM products) OR EXISTS (SELECT 1 FROM customers)
                      OR EXISTS (SELECT 1 FROM orders)"""
        )
    ).scalar_one()
print("Base de données à jour")

# seed.py vide les tables des ventes : on ne le lance que si elles le sont déjà
if ventes_vides:
    sys.path.insert(0, str(dossier_sql))
    import seed

    url = engine.url.set(drivername="postgresql")
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    print("Ajout des ventes de démonstration...")
    seed.main()

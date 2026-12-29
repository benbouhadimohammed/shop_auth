"""Envoie chaque nuit les nouvelles commandes à l'API, avec une clé d'API."""
import logging
import os
import random
import sys

import requests
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

load_dotenv()
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
API_KEY = os.getenv("API_KEY")
NB_COMMANDES = 20
PRODUITS = ["Smartphone", "Casque audio", "Clavier", "Souris", "Cafetière", "Baskets"]

logging.basicConfig(
    stream=sys.stdout, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
)
logging.getLogger("urllib3").setLevel(logging.ERROR)


def nouvelles_commandes() -> list[dict]:
    """Simulation : en vrai, on lirait ici les commandes de la journée (fichier, caisse...)."""
    return [
        {
            "customer_id": random.randint(1, 500),
            "payment_method": random.choice(["cash", "cib", "edahabia"]),
            "status": "paid",
            "items": [
                {"product": produit, "quantity": random.randint(1, 3)}
                for produit in random.sample(PRODUITS, random.randint(1, 3))
            ],
        }
        for _ in range(NB_COMMANDES)
    ]


def envoyer(commandes: list[dict]) -> requests.Response:
    # On réessaie seulement si la connexion n'a pas pu s'ouvrir. Après un envoi sans
    # réponse, le lot est peut-être déjà enregistré : le renvoyer créerait des doublons.
    essais = Retry(total=None, connect=3, read=0, redirect=0, status=0, other=0, backoff_factor=5)
    with requests.Session() as session:
        session.mount("http://", HTTPAdapter(max_retries=essais))
        session.mount("https://", HTTPAdapter(max_retries=essais))
        return session.post(
            f"{API_URL}/api/orders/ingest",
            json=commandes,
            headers={"X-API-Key": API_KEY},
            timeout=30,
        )


def main() -> int:
    if not API_KEY:
        logging.error("API_KEY manquante dans .env")
        return 1
    try:
        reponse = envoyer(nouvelles_commandes())
    except requests.ConnectionError:
        logging.error("Serveur injoignable : %s", API_URL)
        return 1
    except requests.RequestException as erreur:
        logging.error("Pas de réponse, vérifiez la base avant de relancer : %s", erreur)
        return 1

    if reponse.status_code == 401:
        logging.error("Clé refusée : inconnue, expirée ou révoquée")
        return 1
    if not reponse.ok:
        logging.error("Erreur %s : %s", reponse.status_code, reponse.text[:300])
        return 1
    logging.info("%s commandes enregistrées", reponse.json()["inserted"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
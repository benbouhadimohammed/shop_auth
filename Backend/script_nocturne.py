import os
import random
import sys

import requests
from dotenv import load_dotenv

load_dotenv()
cle = os.getenv("API_KEY")
if not cle:
    sys.exit("API_KEY manquante dans .env")

for _ in range(20):
    reponse = requests.post(
        "http://127.0.0.1:8000/api/orders",
        headers={"X-API-Key": cle},
        json={"product": random.choice(["Clavier", "Souris", "Casque"]),
              "quantity": random.randint(1, 5),
              "price": random.randint(1000, 30000)},
        timeout=10,
    )
    if reponse.status_code == 401:
        sys.exit("Clé refusée")
    reponse.raise_for_status()
print("20 commandes envoyées")
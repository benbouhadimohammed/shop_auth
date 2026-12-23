import os
import time
import requests

BASE = os.getenv("API_URL", "http://localhost:3000")  # HTTPS dans la version finale
CLIENT_ID = os.getenv("CLIENT_ID", "spark-job")
CLIENT_SECRET = os.getenv("CLIENT_SECRET", "secret-de-test")


class ClientAPI:
    def __init__(self):
        self.token = None

    def demander_token(self):
        r = requests.post(f"{BASE}/auth/token",
                          data={"grant_type": "client_credentials"},
                          auth=(CLIENT_ID, CLIENT_SECRET), timeout=10)
        r.raise_for_status()
        self.token = r.json()["access_token"]
        print("Nouveau token obtenu")

    def get(self, chemin):
        if self.token is None:
            self.demander_token()
        for essai in range(2):
            r = requests.get(f"{BASE}{chemin}",
                             headers={"Authorization": f"Bearer {self.token}"},
                             timeout=10)
            if r.status_code == 401 and essai == 0:
                print("Token expiré : renouvellement")
                self.demander_token()
                continue
            r.raise_for_status()
            return r.json()


if __name__ == "__main__":
    api = ClientAPI()
    print(api.get("/api/data"))
    # Test du renouvellement : lancer le serveur avec DUREE_TOKEN=5
    time.sleep(7)
    print(api.get("/api/data"))
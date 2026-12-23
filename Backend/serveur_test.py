# Serveur de TEST (à intégrer ensuite dans le serveur du groupe)
import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import APIRouter, Depends, FastAPI, Form, HTTPException
from fastapi.security import (HTTPAuthorizationCredentials, HTTPBasic,
                              HTTPBasicCredentials, HTTPBearer)

router = APIRouter()  # Mohammed : app.include_router(router)
basic = HTTPBasic()
bearer = HTTPBearer(auto_error=False)
DUREE = int(os.getenv("DUREE_TOKEN", "900"))  # secondes
CLE_PRIVEE = rsa.generate_private_key(public_exponent=65537, key_size=2048)
CLE_PUBLIQUE = CLE_PRIVEE.public_key()

# Sans base de données pour les tests ; plus tard : PostgreSQL
CLIENTS = {"spark-job": {"hash": bcrypt.hashpw(b"secret-de-test", bcrypt.gensalt()),
                         "role": "job"}}


@router.post("/auth/token")
def token(grant_type: str = Form(...), auth: HTTPBasicCredentials = Depends(basic)):
    if grant_type != "client_credentials":
        raise HTTPException(400, "unsupported_grant_type")
    client = CLIENTS.get(auth.username)
    if not client or not bcrypt.checkpw(auth.password.encode()[:72], client["hash"]):
        raise HTTPException(401, "invalid_client")
    charge = {"sub": auth.username, "role": client["role"],
              "iss": "auth-service", "aud": "api-bigdata",
              "exp": datetime.now(timezone.utc) + timedelta(seconds=DUREE)}
    return {"access_token": jwt.encode(charge, CLE_PRIVEE, algorithm="RS256"),
            "token_type": "Bearer", "expires_in": DUREE}


def verifier_jwt(cred: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        return jwt.decode(cred.credentials if cred else "", CLE_PUBLIQUE,
                          algorithms=["RS256"], issuer="auth-service",
                          audience="api-bigdata")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "token invalide ou expiré")


@router.get("/api/data")
def data(client: dict = Depends(verifier_jwt)):
    return [
        {"id": 1, "produit": "Clavier", "quantite": 2, "prix": 3000},
        {"id": 2, "produit": "Souris", "quantite": 5, "prix": 1200},
        {"id": 3, "produit": "Clavier", "quantite": 1, "prix": 3000},
        {"id": 4, "produit": "Ecran", "quantite": 1, "prix": 28000},
    ]


app = FastAPI()
app.include_router(router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, port=3000)
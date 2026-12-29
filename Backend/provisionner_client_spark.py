"""Enregistre l'empreinte bcrypt du secret CLIENT_SECRET dans machine_clients."""
import os

import bcrypt
from dotenv import load_dotenv
from sqlalchemy import text

load_dotenv()


def main():
    client_id = os.getenv("CLIENT_ID", "spark-job")
    client_secret = os.getenv("CLIENT_SECRET")
    if not client_secret:
        raise RuntimeError("CLIENT_SECRET doit être défini dans .env")

    from database import engine

    secret_hash = bcrypt.hashpw(
        client_secret.encode("utf-8")[:72], bcrypt.gensalt()
    ).decode("utf-8")
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                INSERT INTO machine_clients
                    (client_id, secret_hash, role, active, failed_attempts, locked_until)
                VALUES
                    (:client_id, :secret_hash, 'spark_job', TRUE, 0, NULL)
                ON CONFLICT (client_id) DO UPDATE SET
                    secret_hash = EXCLUDED.secret_hash,
                    role = EXCLUDED.role,
                    active = TRUE,
                    failed_attempts = 0,
                    locked_until = NULL
                """
            ),
            {"client_id": client_id, "secret_hash": secret_hash},
        )
    print(f"Client machine {client_id!r} provisionné (empreinte bcrypt uniquement).")


if __name__ == "__main__":
    main()

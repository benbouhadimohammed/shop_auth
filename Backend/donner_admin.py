"""Donne le rôle admin à un compte existant :  python donner_admin.py nom@exemple.dz"""
import sys

from database import SessionLocal, User

if len(sys.argv) != 2:
    sys.exit("Usage : python donner_admin.py nom@exemple.dz")

with SessionLocal() as db:
    user = db.query(User).filter(User.username == sys.argv[1].strip().lower()).first()
    if user is None:
        sys.exit("Compte introuvable : créez-le d'abord sur la page d'inscription")
    user.role = "admin"
    db.commit()
print("Compte admin. Reconnectez-vous pour que le nouveau rôle soit pris en compte.")

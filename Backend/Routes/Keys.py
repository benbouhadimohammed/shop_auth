from fastapi import APIRouter, Depends
from app.deps import require_auth

router = APIRouter()

@router.post("/api-keys")
def create_api_key(payload: dict, user=Depends(require_auth)):
    # Membre 5 : génération + stockage SHA-256
    return {"message": "todo_create_api_key", "by": user}
from fastapi import APIRouter

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/login")
def login():
    return {"message": "Login route"}

@router.post("/verify-totp")
def verify_totp():
    return {"message": "TOTP route"}

@router.post("/refresh")
def refresh():
    return {"message": "Refresh token route"}
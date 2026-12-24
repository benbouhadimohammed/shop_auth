from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from totp import auth_router, limiter

from database import Base, engine
from Routes.Keys import router as keys_router

app = FastAPI()
Base.metadata.create_all(bind=engine)  # crée les tables
app.include_router(keys_router, prefix="/api")

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.include_router(auth_router)
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from database import Base, engine
from Routes.Keys import router as keys_router
from Routes.machine_auth import router as machine_auth_router
from Routes.sales import router as sales_router
from totp import auth_router, limiter

app = FastAPI()
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

Base.metadata.create_all(bind=engine)  # crée les tables

app.include_router(auth_router)
app.include_router(machine_auth_router)
app.include_router(keys_router)
app.include_router(sales_router, prefix="/api")

# Toujours en dernier : "/" capture toutes les routes restantes
frontend_dir = Path(__file__).resolve().parent.parent / "Frontend"
app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")
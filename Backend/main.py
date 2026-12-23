from fastapi import FastAPI

from database import Base, engine
from Routes.Keys import router as keys_router

app = FastAPI()
Base.metadata.create_all(bind=engine)  # crée les tables
app.include_router(keys_router, prefix="/api")
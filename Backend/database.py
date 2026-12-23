import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, func
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()
engine = create_engine(os.environ["DATABASE_URL"], connect_args={"client_encoding": "utf8"})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class ApiKey(Base):
    __tablename__ = "api_keys"
    id = Column(Integer, primary_key=True)
    client_name = Column(String(100), nullable=False)
    key_hash = Column(String(64), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True))


class AuthLog(Base):
    __tablename__ = "auth_logs"
    id = Column(Integer, primary_key=True)
    identity = Column(String(100))
    method = Column(String(20), nullable=False)
    success = Column(Boolean, nullable=False)
    reason = Column(String(50))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
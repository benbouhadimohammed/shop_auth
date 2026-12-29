import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, BigInteger, Column, Integer, String, Text, Boolean, DateTime, func
from sqlalchemy.dialects.postgresql import INET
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


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)  # l'e-mail
    password_hash = Column(Text, nullable=False)  # bcrypt
    totp_secret_enc = Column(Text)  # secret TOTP chiffré
    last_totp_step = Column(BigInteger)  # vide tant que la 2FA n'est pas activée
    role = Column(String(20), nullable=False, default="analyst", server_default="analyst")
    failed_attempts = Column(Integer, nullable=False, default=0, server_default="0")
    locked_until = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ApiKey(Base):
    __tablename__ = "api_keys"
    id = Column(Integer, primary_key=True)
    client_name = Column(String(100), nullable=False)
    key_hash = Column(String(64), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True))


class MachineClient(Base):
    __tablename__ = "machine_clients"
    client_id = Column(String(50), primary_key=True)
    secret_hash = Column(Text, nullable=False)
    role = Column(String(20), nullable=False, default="spark_job", server_default="spark_job")
    active = Column(Boolean, nullable=False, default=True, server_default="true")
    failed_attempts = Column(Integer, nullable=False, default=0, server_default="0")
    locked_until = Column(DateTime(timezone=True))


class AuthLog(Base):
    __tablename__ = "auth_logs"
    id = Column(Integer, primary_key=True)
    identity = Column(String(100))
    method = Column(String(20), nullable=False)
    success = Column(Boolean, nullable=False)
    reason = Column(String(50))
    ip_address = Column(INET)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
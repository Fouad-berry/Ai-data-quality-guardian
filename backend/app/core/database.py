import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from dotenv import load_dotenv

load_dotenv()


# Database configuration

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is not configured.")


# SQLAlchemy engine

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)


# Session factory

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False
)


# Base model

class Base(DeclarativeBase):
    pass


# Database dependency

def get_db():

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()

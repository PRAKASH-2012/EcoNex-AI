import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./ecomind.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass

def ensure_schema(engine):
    """Add columns introduced after initial SQLite deployments."""
    if not str(engine.url).startswith("sqlite"):
        return
    with engine.connect() as connection:
        from sqlalchemy import text
        for table, column, ddl in (
            ("factories", "industry", "TEXT DEFAULT 'Manufacturing'"),
            ("factories", "is_active", "INTEGER DEFAULT 1"),
            ("machines", "status", "TEXT DEFAULT 'active'"),
            ("machines", "rated_power_kw", "FLOAT DEFAULT 0"),
        ):
            columns = {row[1] for row in connection.execute(text(f"PRAGMA table_info({table})"))}
            if column not in columns:
                connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

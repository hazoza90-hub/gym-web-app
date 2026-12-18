import os
import shutil
from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "gym.db")
BACKUP_DIR = os.path.join(BASE_DIR, "backups")
os.makedirs(BACKUP_DIR, exist_ok=True)

SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_backup_snapshot() -> dict:
    """NFR-1.7: Create an automated/on-demand database backup snapshot."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"gym_backup_{ts}.db"
    dest = os.path.join(BACKUP_DIR, filename)
    if os.path.exists(DB_PATH):
        shutil.copy2(DB_PATH, dest)
    size_bytes = os.path.getsize(dest) if os.path.exists(dest) else 0
    return {"filename": filename, "path": dest, "size_bytes": size_bytes, "created_at": ts}

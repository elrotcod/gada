"""Standalone seed command (safe to run repeatedly)."""

from app.database import SessionLocal
from app.services.seed import seed_if_empty

if __name__ == "__main__":
    db = SessionLocal()
    try:
        seeded = seed_if_empty(db)
        print("Seeded GADA sample data." if seeded else "Database already seeded; no changes.")
    finally:
        db.close()

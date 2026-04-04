"""
Database connection and session management.
Re-exports engine and SessionLocal from session.py for consistent imports.
"""

from app.db.session import engine, SessionLocal

__all__ = ["engine", "SessionLocal"]

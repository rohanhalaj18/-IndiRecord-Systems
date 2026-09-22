"""SQLAlchemy models.

Stage 0: placeholder. Stage 4+ will define:
- Document
- LandRecord
- ValidationResult
- AuditLog
- User / Role
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass

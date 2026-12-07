import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Text, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class ItikafRegistration(Base):
    __tablename__ = "itikaf_registrations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    registration_code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    season_label: Mapped[str] = mapped_column(String(32), default="1447/2026", index=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    full_name: Mapped[str] = mapped_column(String(200))
    id_number: Mapped[str] = mapped_column(String(80), index=True)
    phone_number: Mapped[str] = mapped_column(String(40))
    next_of_kin_name: Mapped[str] = mapped_column(String(200))
    next_of_kin_phone: Mapped[str] = mapped_column(String(40))
    residential_area: Mapped[str] = mapped_column(String(200))
    medical_condition: Mapped[str] = mapped_column(Text, default="None")

    passport_photo_url: Mapped[str] = mapped_column(String(500))
    id_document_url: Mapped[str] = mapped_column(String(500))

    status: Mapped[str] = mapped_column(String(32), default="Pending", index=True)
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

import uuid
from datetime import date, datetime
from typing import Optional
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class ItikafSeason(Base):
    __tablename__ = "itikaf_seasons"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(160))
    season_label: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    hijri_year: Mapped[str] = mapped_column(String(16))
    gregorian_year: Mapped[int] = mapped_column(Integer)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    max_capacity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_per_user: Mapped[int] = mapped_column(Integer, default=3)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ItikafRegistration(Base):
    __tablename__ = "itikaf_registrations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    registration_code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    season_id: Mapped[Optional[int]] = mapped_column(ForeignKey("itikaf_seasons.id", ondelete="SET NULL"), nullable=True, index=True)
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

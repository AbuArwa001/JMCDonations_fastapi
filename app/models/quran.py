from datetime import datetime
from typing import List, Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class Reciter(Base):
    __tablename__ = "reciters"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    photo: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    server_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    style: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, default="Murattal")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    surah_audios: Mapped[List["SurahAudio"]] = relationship(
        "SurahAudio", back_populates="reciter", cascade="all, delete-orphan"
    )


class SurahAudio(Base):
    __tablename__ = "surah_audios"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    surah_number: Mapped[int] = mapped_column(Integer)
    reciter_id: Mapped[int] = mapped_column(ForeignKey("reciters.id", ondelete="CASCADE"))
    reciter: Mapped["Reciter"] = relationship("Reciter", back_populates="surah_audios")

    audio_url: Mapped[str] = mapped_column(String(1000))
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class QuranSettings(Base):
    __tablename__ = "quran_settings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    default_reciter_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("reciters.id", ondelete="SET NULL"), nullable=True
    )
    default_view_mode: Mapped[str] = mapped_column(String(40), default="realMushaf", server_default="realMushaf")
    default_font_size: Mapped[float] = mapped_column(Float, default=22.0, server_default="22.0")
    enable_audio_playback: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    enable_audio_downloads: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    enable_mushaf_mode: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    enable_flowing_mode: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    featured_surah_number: Mapped[int] = mapped_column(Integer, default=18, server_default="18")
    featured_note: Mapped[Optional[str]] = mapped_column(
        String(300), nullable=True, default="Recommended reading: Surah Al-Kahf"
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

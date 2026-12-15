from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class ReciterBase(BaseModel):
    code: Optional[str] = None
    name: str
    bio: Optional[str] = None
    photo: Optional[str] = None
    server_url: Optional[str] = None
    style: Optional[str] = "Murattal"
    is_active: bool = True
    is_default: bool = False
    sort_order: int = 0


class ReciterCreate(ReciterBase):
    pass


class ReciterUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    bio: Optional[str] = None
    photo: Optional[str] = None
    server_url: Optional[str] = None
    style: Optional[str] = None
    is_active: Optional[bool] = None
    is_default: Optional[bool] = None
    sort_order: Optional[int] = None


class ReciterResponse(ReciterBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


class SurahAudioBase(BaseModel):
    surah_number: int = Field(ge=1, le=114)
    reciter_id: int
    audio_url: str
    duration_seconds: Optional[int] = None


class SurahAudioCreate(SurahAudioBase):
    pass


class SurahAudioUpdate(BaseModel):
    surah_number: Optional[int] = Field(default=None, ge=1, le=114)
    reciter_id: Optional[int] = None
    audio_url: Optional[str] = None
    duration_seconds: Optional[int] = None


class SurahAudioResponse(SurahAudioBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


class QuranSettingsResponse(BaseModel):
    id: int
    default_reciter_id: Optional[int] = None
    default_view_mode: str = "realMushaf"
    default_font_size: float = 22.0
    enable_audio_playback: bool = True
    enable_audio_downloads: bool = True
    enable_mushaf_mode: bool = True
    enable_flowing_mode: bool = True
    featured_surah_number: int = 18
    featured_note: Optional[str] = None
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class QuranSettingsUpdate(BaseModel):
    default_reciter_id: Optional[int] = None
    default_view_mode: Optional[str] = None
    default_font_size: Optional[float] = Field(default=None, ge=16.0, le=38.0)
    enable_audio_playback: Optional[bool] = None
    enable_audio_downloads: Optional[bool] = None
    enable_mushaf_mode: Optional[bool] = None
    enable_flowing_mode: Optional[bool] = None
    featured_surah_number: Optional[int] = Field(default=None, ge=1, le=114)
    featured_note: Optional[str] = None

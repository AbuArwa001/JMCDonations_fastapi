import uuid
from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class ItikafSeasonCreate(BaseModel):
    title: str
    season_label: str
    hijri_year: str
    gregorian_year: int
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    max_capacity: Optional[int] = None
    max_per_user: int = 3
    description: Optional[str] = None
    is_open: bool = True


class ItikafSeasonUpdate(BaseModel):
    title: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    max_capacity: Optional[int] = None
    max_per_user: Optional[int] = None
    description: Optional[str] = None
    is_open: Optional[bool] = None


class ItikafSeasonResponse(BaseModel):
    id: int
    title: str
    season_label: str
    hijri_year: str
    gregorian_year: int
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    max_capacity: Optional[int] = None
    max_per_user: int = 3
    description: Optional[str] = None
    is_open: bool
    registration_count: int = 0
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ItikafRegistrationResponse(BaseModel):
    id: int
    registration_code: str
    season_id: Optional[int] = None
    season_label: str
    user_id: Optional[uuid.UUID] = None
    full_name: str
    id_number: str
    phone_number: str
    next_of_kin_name: str
    next_of_kin_phone: str
    residential_area: str
    medical_condition: str
    passport_photo_url: str
    id_document_url: str
    status: str
    admin_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ItikafStatusUpdate(BaseModel):
    status: Optional[str] = None
    admin_notes: Optional[str] = None

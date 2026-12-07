import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class ItikafRegistrationResponse(BaseModel):
    id: int
    registration_code: str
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

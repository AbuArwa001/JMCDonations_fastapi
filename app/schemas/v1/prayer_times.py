from datetime import datetime, date as date_type, time
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

class CityBase(BaseModel):
    name: str
    latitude: float
    longitude: float
    timezone: str = "Africa/Nairobi"
    is_active: bool = True

class CityCreate(CityBase):
    pass

class CityUpdate(BaseModel):
    name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    timezone: Optional[str] = None
    is_active: Optional[bool] = None

class CityResponse(CityBase):
    id: int
    model_config = ConfigDict(from_attributes=True)

class PrayerCalculationSettingsResponse(BaseModel):
    id: int
    calculation_method: str
    hijri_day_offset: int = 0
    hijri_rollover_at_maghrib: bool = True
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

class PrayerCalculationSettingsUpdate(BaseModel):
    calculation_method: Optional[str] = None
    hijri_day_offset: Optional[int] = Field(default=None, ge=-3, le=3)
    hijri_rollover_at_maghrib: Optional[bool] = None

class PrayerTimeOverrideBase(BaseModel):
    city_id: int
    date: Optional[date_type] = None
    prayer_name: str
    overridden_time: time
    reason: Optional[str] = None
    is_daily: bool = False

class PrayerTimeOverrideCreate(PrayerTimeOverrideBase):
    pass

class PrayerTimeOverrideResponse(PrayerTimeOverrideBase):
    id: int
    model_config = ConfigDict(from_attributes=True)

class DailyPrayerTimesResponse(BaseModel):
    city: str
    date: date_type
    fajr: str
    sunrise: str = "06:25"
    dhuhr: str
    asr: str
    maghrib: str
    isha: str
    hijri_date: Optional[str] = None
    calculation_method: Optional[str] = None
    hijri_day_offset: int = 0
    hijri_rollover_at_maghrib: bool = True
    server_time_eat: Optional[str] = None
    server_clock_eat: Optional[str] = None


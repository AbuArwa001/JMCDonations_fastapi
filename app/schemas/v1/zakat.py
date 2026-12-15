import uuid
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class NisabRateBase(BaseModel):
    gold_price_per_gram: float
    silver_price_per_gram: float
    currency: str = "KES"


class NisabRateCreate(NisabRateBase):
    pass


class NisabRateUpdate(BaseModel):
    gold_price_per_gram: Optional[float] = None
    silver_price_per_gram: Optional[float] = None
    currency: Optional[str] = None


class NisabRateResponse(NisabRateBase):
    id: uuid.UUID
    updated_at: datetime
    updated_by_id: Optional[uuid.UUID] = None
    model_config = ConfigDict(from_attributes=True)


class ZakatWalletConfigUpdate(BaseModel):
    paybill_number: Optional[str] = None
    account_reference: Optional[str] = None
    bank_account_id: Optional[uuid.UUID] = None
    annual_target: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = None


class ZakatWalletConfigResponse(BaseModel):
    id: int
    paybill_number: Optional[str] = None
    account_reference: str = "JamiaZakat"
    bank_account_id: Optional[uuid.UUID] = None
    zakat_drive_id: Optional[uuid.UUID] = None
    annual_target: float = 0.0
    notes: Optional[str] = None
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ZakatDisbursementCreate(BaseModel):
    beneficiary_name: str
    beneficiary_contact: Optional[str] = None
    asnaf_category: str
    amount: float = Field(gt=0)
    disbursement_method: str = "M-Pesa B2C"
    reference_code: Optional[str] = None
    notes: Optional[str] = None
    disbursed_at: Optional[datetime] = None


class ZakatDisbursementResponse(BaseModel):
    id: uuid.UUID
    beneficiary_name: str
    beneficiary_contact: Optional[str] = None
    asnaf_category: str
    amount: float
    disbursement_method: str
    reference_code: Optional[str] = None
    notes: Optional[str] = None
    disbursed_at: datetime
    recorded_by_id: Optional[uuid.UUID] = None
    model_config = ConfigDict(from_attributes=True)

import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, AliasChoices

class BankAccountBase(BaseModel):
    bank_name: str
    account_name: str
    account_number: str
    paybill_number: Optional[str] = None
    is_active: bool = True
    consumer_key: Optional[str] = None
    consumer_secret: Optional[str] = None
    passkey: Optional[str] = None
    initiator_name: Optional[str] = None
    security_credential: Optional[str] = None

class BankAccountCreate(BankAccountBase):
    pass

class BankAccountUpdate(BaseModel):
    bank_name: Optional[str] = None
    account_name: Optional[str] = None
    account_number: Optional[str] = None
    paybill_number: Optional[str] = None
    is_active: Optional[bool] = None
    consumer_key: Optional[str] = None
    consumer_secret: Optional[str] = None
    passkey: Optional[str] = None
    initiator_name: Optional[str] = None
    security_credential: Optional[str] = None

class BankAccountResponse(BankAccountBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

class BankAccountSummary(BaseModel):
    id: uuid.UUID
    bank_name: str
    account_name: str
    account_number: str
    paybill_number: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

class TransferCreate(BaseModel):
    destination_account_id: uuid.UUID = Field(
        validation_alias=AliasChoices("destination_account_id", "destination_account")
    )
    amount: float = Field(gt=0)
    source_paybill: Optional[str] = None
    description: Optional[str] = None

class TransferResponse(BaseModel):
    id: uuid.UUID
    source_paybill: str
    destination_account_id: Optional[uuid.UUID] = None
    destination_account_details: Optional[BankAccountSummary] = Field(
        default=None, validation_alias="destination_account"
    )
    initiated_by_id: Optional[uuid.UUID] = None
    amount: float
    status: str
    transaction_reference: Optional[str] = None
    description: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


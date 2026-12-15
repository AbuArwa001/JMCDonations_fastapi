import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class NisabRate(Base):
    __tablename__ = "nisab_rates"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    gold_price_per_gram: Mapped[float] = mapped_column(Numeric(10, 2))
    silver_price_per_gram: Mapped[float] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(String(10), default="KES")

    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_by = relationship("User")


class ZakatWalletConfig(Base):
    __tablename__ = "zakat_wallet_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    paybill_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, default="150770")
    account_reference: Mapped[str] = mapped_column(String(100), default="JamiaZakat", server_default="JamiaZakat")
    bank_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("bank_accounts.id", ondelete="SET NULL"), nullable=True
    )
    bank_account = relationship("BankAccount")
    zakat_drive_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("donations.id", ondelete="SET NULL"), nullable=True
    )
    annual_target: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ZakatDisbursement(Base):
    __tablename__ = "zakat_disbursements"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    beneficiary_name: Mapped[str] = mapped_column(String(200))
    beneficiary_contact: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    asnaf_category: Mapped[str] = mapped_column(String(80), default="Fuqara (Poor)")
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    disbursement_method: Mapped[str] = mapped_column(String(50), default="M-Pesa B2C")
    reference_code: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    disbursed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    recorded_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    recorded_by = relationship("User")

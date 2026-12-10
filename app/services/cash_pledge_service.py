import uuid
from typing import Any, Dict, Optional, Union
from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.transactions import Transaction
from app.repositories.transaction_repo import TransactionRepository
from app.services.donation_resolver import resolve_donation_id


class CashPledgeInput(BaseModel):
    amount: float = Field(gt=0)
    donation: Optional[str] = None
    donation_id: Optional[Union[uuid.UUID, str]] = None
    donor_name: Optional[str] = None
    phone_number: Optional[str] = None


class CashPledgeService:
    async def initiate_cash_pledge(
        self, db: AsyncSession, payload: CashPledgeInput, user: Any = None
    ) -> Dict[str, Any]:
        raw_don = payload.donation_id or payload.donation
        don_id, don_obj = await resolve_donation_id(db, str(raw_don) if raw_don else None)
        if not don_id:
            raise HTTPException(status_code=404, detail="Donation campaign not found.")

        ref = f"CASH-{uuid.uuid4().hex[:8].upper()}"
        donor_name = (payload.donor_name or "").strip() or (
            getattr(user, "full_name", None) or getattr(user, "email", None) or "Cash Donor"
        )
        phone = (payload.phone_number or "").strip() or getattr(user, "phone_number", None)

        tx = Transaction(
            donation_id=don_id,
            user_id=user.id if user else None,
            amount=payload.amount,
            payment_method="Cash",
            payment_status="Pending",
            transaction_reference=ref,
            account_name=donor_name[:100],
            account_number=phone[:100] if phone else None,
        )
        created = await TransactionRepository(db).create(tx)
        await db.commit()

        return {
            "id": str(created.id),
            "transaction_reference": ref,
            "amount": float(created.amount),
            "payment_method": "Cash",
            "payment_status": "Pending",
            "donation_id": str(don_id),
            "donation_title": don_obj.title if don_obj else "Jamia Mosque Donation",
            "donor_name": donor_name,
            "message": "Cash pledge recorded. Present this reference code at the Jamia Mosque Nairobi Office to complete your donation.",
        }


cash_pledge_service = CashPledgeService()

import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, require_permission
from app.core.config import settings
from app.models.transactions import Transfer
from app.repositories.account_repo import BankAccountRepository, TransferRepository
from app.schemas.v1.accounts import TransferCreate, TransferResponse
from app.services.mpesa_b2b import mpesa_b2b_service
from app.services.mpesa_b2b_callbacks import handle_b2b_result, handle_b2b_timeout

router = APIRouter()


@router.get("/", response_model=List[TransferResponse])
@router.get("", response_model=List[TransferResponse], include_in_schema=False)
async def list_transfers(
    current_user=Depends(require_permission("transfers.view")),
    db: AsyncSession = Depends(get_db),
):
    return await TransferRepository(db).list_transfers()


@router.post("/", response_model=TransferResponse, status_code=status.HTTP_201_CREATED)
@router.post("", response_model=TransferResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def initiate_transfer(
    data: TransferCreate,
    current_user=Depends(require_permission("transfers.manage")),
    db: AsyncSession = Depends(get_db),
):
    account = await BankAccountRepository(db).get(data.destination_account_id)
    if not account or not account.is_active:
        raise HTTPException(status_code=404, detail="Active destination bank account not found.")
    if not account.paybill_number or not account.account_number:
        raise HTTPException(
            status_code=400,
            detail="Destination bank account must have both a bank Paybill number and Account number configured.",
        )

    source_paybill = (data.source_paybill or settings.MPESA_SHORTCODE or "").strip()
    if not source_paybill:
        raise HTTPException(status_code=400, detail="Source M-Pesa Paybill (MPESA_SHORTCODE) is not configured.")

    try:
        daraja_resp = await mpesa_b2b_service.initiate_b2b_payment(
            amount=data.amount,
            party_a=source_paybill,
            party_b=account.paybill_number,
            account_reference=account.account_number,
            remarks=data.description or f"Settlement to {account.bank_name}",
            initiator_name=account.initiator_name,
            security_credential=account.security_credential,
            consumer_key=account.consumer_key,
            consumer_secret=account.consumer_secret,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    ref = daraja_resp.get("OriginatorConversationID") or daraja_resp.get("ConversationID") or f"TRF-{uuid.uuid4().hex[:8].upper()}"
    transfer = Transfer(
        source_paybill=source_paybill,
        destination_account_id=account.id,
        initiated_by_id=current_user.id,
        amount=data.amount,
        description=data.description or f"B2B to {account.bank_name} ({account.account_number})",
        transaction_reference=ref,
        status="Pending",
    )
    created = await TransferRepository(db).create(transfer)
    await db.commit()
    created.destination_account = account
    return created


@router.post("/b2b/result")
@router.post("/b2b/result/")
async def b2b_result_callback(request: Request, db: AsyncSession = Depends(get_db)):
    await handle_b2b_result(await request.json(), db)
    return {"ResultCode": 0, "ResultDesc": "Accepted"}


@router.post("/b2b/timeout")
@router.post("/b2b/timeout/")
async def b2b_timeout_callback(request: Request, db: AsyncSession = Depends(get_db)):
    await handle_b2b_timeout(await request.json(), db)
    return {"ResultCode": 0, "ResultDesc": "Accepted"}

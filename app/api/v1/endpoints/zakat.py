import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.models.transactions import BankAccount
from app.models.zakat import ZakatDisbursement
from app.schemas.v1.transactions import TransactionResponse
from app.schemas.v1.zakat import (
    NisabRateCreate,
    NisabRateResponse,
    ZakatDisbursementCreate,
    ZakatDisbursementResponse,
    ZakatWalletConfigResponse,
    ZakatWalletConfigUpdate,
)
from app.repositories.community_repo import CommunityRepository
from app.services.community_service import CommunityService
from app.services.transaction_service import TransactionService
from app.services.zakat_wallet_service import (
    ensure_zakat_drive_and_config,
    get_zakat_wallet_summary,
    list_zakat_transactions,
)

router = APIRouter()


@router.get("/nisab", response_model=NisabRateResponse)
@router.get("/nisab/", response_model=NisabRateResponse)
@router.get("/nisab-rate", response_model=NisabRateResponse)
@router.get("/nisab-rate/", response_model=NisabRateResponse)
async def get_nisab(db: AsyncSession = Depends(get_db)):
    rate = await CommunityRepository(db).get_latest_nisab()
    if not rate:
        raise HTTPException(status_code=404, detail="Nisab rate not set")
    return rate


@router.put("/nisab", response_model=NisabRateResponse)
@router.put("/nisab/", response_model=NisabRateResponse)
@router.post("/nisab", response_model=NisabRateResponse)
@router.post("/nisab/", response_model=NisabRateResponse)
@router.patch("/nisab", response_model=NisabRateResponse)
@router.patch("/nisab/", response_model=NisabRateResponse)
@router.put("/nisab-rate", response_model=NisabRateResponse)
@router.put("/nisab-rate/", response_model=NisabRateResponse)
@router.patch("/nisab-rate", response_model=NisabRateResponse)
@router.patch("/nisab-rate/", response_model=NisabRateResponse)
@router.post("/nisab-rate", response_model=NisabRateResponse)
@router.post("/nisab-rate/", response_model=NisabRateResponse)
async def update_nisab(
    data: NisabRateCreate,
    current_user=Depends(require_permission("zakat.manage")),
    db: AsyncSession = Depends(get_db),
):
    return await CommunityService(db).update_nisab_rates(data.gold_price_per_gram, data.silver_price_per_gram, current_user.id)


@router.get("/public-drive")
@router.get("/public-drive/", include_in_schema=False)
async def get_public_zakat_drive(db: AsyncSession = Depends(get_db)):
    drive, cfg = await ensure_zakat_drive_and_config(db)
    return {
        "drive_id": str(drive.id) if drive else "zakat_al_mal",
        "title": drive.title if drive else "Jamia Zakat al-Mal Fund",
        "paybill_number": cfg.paybill_number or (drive.paybill_number if drive else None),
        "account_reference": cfg.account_reference or "JamiaZakat",
    }


@router.get("/wallet")
@router.get("/wallet/", include_in_schema=False)
async def get_zakat_wallet(
    current_user=Depends(require_permission("zakat.manage")),
    db: AsyncSession = Depends(get_db),
):
    return await get_zakat_wallet_summary(db)


@router.put("/wallet/config", response_model=ZakatWalletConfigResponse)
@router.put("/wallet/config/", response_model=ZakatWalletConfigResponse, include_in_schema=False)
async def update_zakat_wallet_config(
    data: ZakatWalletConfigUpdate,
    current_user=Depends(require_permission("zakat.manage")),
    db: AsyncSession = Depends(get_db),
):
    drive, cfg = await ensure_zakat_drive_and_config(db)
    payload = data.model_dump(exclude_unset=True)
    if payload.get("bank_account_id"):
        bank = await db.get(BankAccount, payload["bank_account_id"])
        if not bank:
            raise HTTPException(status_code=404, detail="Selected bank account not found")
    for k, v in payload.items():
        setattr(cfg, k, v)
    if drive:
        if data.paybill_number:
            drive.paybill_number = data.paybill_number
        if data.account_reference:
            drive.account_name = data.account_reference
            drive.account_number = data.account_reference
        if data.annual_target is not None and data.annual_target > 0:
            drive.target_amount = data.annual_target
    await db.commit()
    await db.refresh(cfg)
    return cfg


@router.get("/transactions")
@router.get("/transactions/", include_in_schema=False)
async def list_zakat_wallet_transactions(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status_filter: Optional[str] = Query(None, alias="status"),
    payment_method: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user=Depends(require_permission("zakat.manage")),
    db: AsyncSession = Depends(get_db),
):
    items, total = await list_zakat_transactions(
        db, skip=skip, limit=limit, status_filter=status_filter, payment_method=payment_method, search=search
    )
    return {"items": [TransactionResponse.model_validate(i) for i in items], "total": total}


@router.post("/transactions/{tx_id}/verify-cash", response_model=TransactionResponse)
@router.post("/transactions/{tx_id}/verify-cash/", response_model=TransactionResponse, include_in_schema=False)
async def verify_zakat_cash_transaction(
    tx_id: uuid.UUID,
    current_user=Depends(require_permission("zakat.manage")),
    db: AsyncSession = Depends(get_db),
):
    return await TransactionService(db).verify_cash(tx_id, current_user.id)


@router.get("/disbursements", response_model=List[ZakatDisbursementResponse])
@router.get("/disbursements/", response_model=List[ZakatDisbursementResponse], include_in_schema=False)
async def list_zakat_disbursements(
    current_user=Depends(require_permission("zakat.manage")),
    db: AsyncSession = Depends(get_db),
):
    return list(
        (await db.execute(select(ZakatDisbursement).order_by(ZakatDisbursement.disbursed_at.desc()))).scalars().all()
    )


@router.post("/disbursements", response_model=ZakatDisbursementResponse, status_code=status.HTTP_201_CREATED)
@router.post("/disbursements/", response_model=ZakatDisbursementResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def create_zakat_disbursement(
    data: ZakatDisbursementCreate,
    current_user=Depends(require_permission("zakat.manage")),
    db: AsyncSession = Depends(get_db),
):
    summary = await get_zakat_wallet_summary(db)
    if float(data.amount) > float(summary["available_balance"]):
        raise HTTPException(
            status_code=400,
            detail=f"Disbursement (KES {data.amount:,.0f}) exceeds available Zakat wallet balance (KES {summary['available_balance']:,.0f}).",
        )
    disb = ZakatDisbursement(
        beneficiary_name=data.beneficiary_name.strip(),
        beneficiary_contact=data.beneficiary_contact.strip() if data.beneficiary_contact else None,
        asnaf_category=data.asnaf_category.strip(),
        amount=data.amount,
        disbursement_method=data.disbursement_method.strip(),
        reference_code=(data.reference_code.strip() if data.reference_code else f"ZKT-{uuid.uuid4().hex[:8].upper()}"),
        notes=data.notes,
        recorded_by_id=current_user.id,
        **({"disbursed_at": data.disbursed_at} if data.disbursed_at else {}),
    )
    db.add(disb)
    await db.commit()
    await db.refresh(disb)
    return disb


@router.delete("/disbursements/{disb_id}", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/disbursements/{disb_id}/", status_code=status.HTTP_204_NO_CONTENT, include_in_schema=False)
async def delete_zakat_disbursement(
    disb_id: uuid.UUID,
    current_user=Depends(require_permission("zakat.manage")),
    db: AsyncSession = Depends(get_db),
):
    disb = await db.get(ZakatDisbursement, disb_id)
    if not disb:
        raise HTTPException(status_code=404, detail="Disbursement record not found")
    await db.delete(disb)
    await db.commit()

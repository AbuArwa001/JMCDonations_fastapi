import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, require_permission, get_optional_current_user, get_current_user
from app.repositories.transaction_repo import TransactionRepository
from app.services.transaction_service import TransactionService
from app.services.stk_service import stk_service
from app.services.card_payment_service import card_payment_service
from app.services.paypal_payment_service import paypal_payment_service
from app.services.cash_pledge_service import cash_pledge_service, CashPledgeInput
from app.api.v1.endpoints.transaction_admin import router as admin_tx_router
from app.schemas.v1.transactions import (
    TransactionResponse, TransactionUpdate, BulkDeleteTransactionsRequest,
    BulkDeleteTransactionsResponse, STKPushInput, PayPalInitInput,
    CardPaymentInput, FlutterwaveVerifyInput
)
router = APIRouter()

@router.post("/initiate_stk_push")
@router.post("/initiate-stk-push", include_in_schema=False)
async def initiate_stk_push(payload: STKPushInput, user=Depends(get_optional_current_user), db: AsyncSession = Depends(get_db)):
    return await stk_service.initiate_stk_push(db, payload, user)

@router.get("/check_status")
@router.get("/check-status", include_in_schema=False)
async def check_status(reference: str, db: AsyncSession = Depends(get_db)):
    return await stk_service.check_status(db, reference)

@router.post("/initiate_card_payment", status_code=status.HTTP_201_CREATED)
@router.post("/initiate-card-payment", status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def initiate_card_payment(payload: CardPaymentInput, user=Depends(get_optional_current_user), db: AsyncSession = Depends(get_db)):
    return await card_payment_service.initiate_card(db, payload, user)

@router.post("/verify_flutterwave_payment")
@router.post("/verify-flutterwave-payment", include_in_schema=False)
async def verify_flutterwave_payment(payload: FlutterwaveVerifyInput, user=Depends(get_optional_current_user), db: AsyncSession = Depends(get_db)):
    return await card_payment_service.verify_flutterwave(db, payload, user)

@router.post("/initiate_paypal_payment")
@router.post("/initiate-paypal-payment", include_in_schema=False)
async def initiate_paypal_payment(payload: PayPalInitInput, user=Depends(get_optional_current_user), db: AsyncSession = Depends(get_db)):
    return await paypal_payment_service.initiate_paypal(db, payload, user)

@router.post("/initiate_cash_pledge", status_code=status.HTTP_201_CREATED)
@router.post("/initiate-cash-pledge", status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def initiate_cash_pledge(payload: CashPledgeInput, user=Depends(get_optional_current_user), db: AsyncSession = Depends(get_db)):
    return await cash_pledge_service.initiate_cash_pledge(db, payload, user)

@router.get("/verify/{ref_or_id}", response_model=TransactionResponse)
async def verify_receipt(ref_or_id: str, db: AsyncSession = Depends(get_db)):
    repo = TransactionRepository(db)
    tx = await repo.get_by_reference(ref_or_id)
    if not tx:
        try: tx = await repo.get_with_donation(uuid.UUID(ref_or_id))
        except (ValueError, TypeError): tx = None
    if not tx: tx = await repo.get_by_receipt(ref_or_id)
    if not tx: raise HTTPException(status_code=404, detail="Transaction receipt not found")
    return tx

@router.get("/me", response_model=List[TransactionResponse])
@router.get("/my-donations", response_model=List[TransactionResponse])
async def list_my_transactions(skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100), user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    items, _ = await TransactionRepository(db).search(skip=skip, limit=limit, user_id=user.id, phone_number=user.phone_number)
    return items

@router.get("/", response_model=List[TransactionResponse])
@router.get("", response_model=List[TransactionResponse], include_in_schema=False)
async def list_transactions(
    skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=1000),
    search: Optional[str] = None, donation_id: Optional[uuid.UUID] = Query(None),
    payment_status: Optional[str] = Query(None), status_filter: Optional[str] = Query(None, alias="status"),
    payment_method: Optional[str] = Query(None), mine: Optional[bool] = Query(None),
    user=Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    uid = user.id if (mine or not user.is_admin) else None
    st = payment_status or status_filter
    items, _ = await TransactionRepository(db).search(
        skip=skip, limit=limit, donation_id=donation_id,
        status=st, payment_method=payment_method, search_query=search, user_id=uid,
    )
    return items

@router.post("/verify-cash/{id}", response_model=TransactionResponse)
async def verify_cash(id: uuid.UUID, user=Depends(require_permission("donations.manage")), db: AsyncSession = Depends(get_db)):
    return await TransactionService(db).verify_cash(id, user.id)

@router.post("/bulk-delete", response_model=BulkDeleteTransactionsResponse)
async def bulk_delete_transactions(req: BulkDeleteTransactionsRequest, user=Depends(require_permission("donations.delete")), db: AsyncSession = Depends(get_db)):
    count = await TransactionRepository(db).bulk_delete(req.transaction_ids)
    await db.commit()
    return BulkDeleteTransactionsResponse(deleted_count=count, message=f"Deleted {count} transactions")

@router.get("/{id}", response_model=TransactionResponse)
async def get_transaction(id: uuid.UUID, user=Depends(require_permission("donations.view")), db: AsyncSession = Depends(get_db)):
    tx = await TransactionRepository(db).get_with_donation(id)
    if not tx: raise HTTPException(status_code=404, detail="Transaction not found")
    return tx

router.include_router(admin_tx_router)

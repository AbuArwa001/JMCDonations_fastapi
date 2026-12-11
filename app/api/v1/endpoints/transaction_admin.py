import uuid
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, require_permission
from app.schemas.v1.transactions import TransactionResponse, TransactionUpdate
from app.services.transaction_service import TransactionService

router = APIRouter()


@router.patch("/{id}", response_model=TransactionResponse)
@router.patch("/{id}/", response_model=TransactionResponse, include_in_schema=False)
@router.put("/{id}", response_model=TransactionResponse, include_in_schema=False)
@router.put("/{id}/", response_model=TransactionResponse, include_in_schema=False)
async def update_transaction(
    id: uuid.UUID,
    data: TransactionUpdate,
    user=Depends(require_permission("donations.manage")),
    db: AsyncSession = Depends(get_db),
):
    return await TransactionService(db).update_transaction(id, data, user.id)


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/{id}/", status_code=status.HTTP_204_NO_CONTENT, include_in_schema=False)
async def delete_transaction(
    id: uuid.UUID,
    user=Depends(require_permission("donations.delete")),
    db: AsyncSession = Depends(get_db),
):
    await TransactionService(db).delete_transaction(id)

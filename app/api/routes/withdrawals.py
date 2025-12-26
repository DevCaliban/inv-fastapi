from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_session
from app.schemas import (
    WithdrawalWalletCreate, WithdrawalWalletUpdate, WithdrawalWalletResponse,
    WithdrawalCreate, WithdrawalResponse
)
from app.services import WithdrawalWalletService, WithdrawalService
from app.api.dependencies import get_current_user
from app.models import User, WithdrawalStatus

router = APIRouter(prefix="/withdrawals", tags=["Withdrawals"])


# ============== USER WITHDRAWAL WALLETS ==============

@router.get("/wallets", response_model=List[WithdrawalWalletResponse])
async def get_my_withdrawal_wallets(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get current user's withdrawal wallets"""
    wallets = await WithdrawalWalletService.get_user_wallets(db, current_user.id)
    return wallets


@router.post("/wallets", response_model=WithdrawalWalletResponse, status_code=status.HTTP_201_CREATED)
async def create_withdrawal_wallet(
    wallet_data: WithdrawalWalletCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Create a new withdrawal wallet"""
    wallet = await WithdrawalWalletService.create(db, current_user, wallet_data)
    return wallet


@router.put("/wallets/{wallet_id}", response_model=WithdrawalWalletResponse)
async def update_withdrawal_wallet(
    wallet_id: str,
    wallet_data: WithdrawalWalletUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Update a withdrawal wallet"""
    wallet = await WithdrawalWalletService.get_by_id(db, wallet_id)
    if not wallet or wallet.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Withdrawal wallet not found"
        )
    
    updated_wallet = await WithdrawalWalletService.update(
        db, current_user, wallet, wallet_data
    )
    return updated_wallet


@router.delete("/wallets/{wallet_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_withdrawal_wallet(
    wallet_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Delete a withdrawal wallet"""
    wallet = await WithdrawalWalletService.get_by_id(db, wallet_id)
    if not wallet or wallet.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Withdrawal wallet not found"
        )
    
    try:
        await WithdrawalWalletService.delete(db, wallet)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ============== USER WITHDRAWALS ==============

@router.post("", response_model=WithdrawalResponse, status_code=status.HTTP_201_CREATED)
async def create_withdrawal(
    withdrawal_data: WithdrawalCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Create a new withdrawal request"""
    try:
        withdrawal = await WithdrawalService.create(db, current_user, withdrawal_data)
        return withdrawal
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("", response_model=List[WithdrawalResponse])
async def get_my_withdrawals(
    status: Optional[WithdrawalStatus] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get current user's withdrawals"""
    withdrawals = await WithdrawalService.get_user_withdrawals(
        db, current_user.id, status=status, skip=skip, limit=limit
    )
    return withdrawals


@router.get("/{withdrawal_id}", response_model=WithdrawalResponse)
async def get_withdrawal(
    withdrawal_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get specific withdrawal"""
    withdrawal = await WithdrawalService.get_by_id(db, withdrawal_id)
    if not withdrawal or withdrawal.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Withdrawal not found"
        )
    return withdrawal

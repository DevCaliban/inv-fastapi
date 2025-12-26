from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_session
from app.schemas import (
    CryptoWalletResponse, DepositCreate, DepositResponse
)
from app.services import CryptoWalletService, DepositService
from app.api.dependencies import get_current_user
from app.models import User, TransactionStatus

router = APIRouter(prefix="/deposits", tags=["Deposits"])


# ============== CRYPTO WALLETS (for viewing available deposit addresses) ==============

@router.get("/crypto-wallets", response_model=List[CryptoWalletResponse])
async def get_crypto_wallets(
    db: AsyncSession = Depends(get_async_session)
):
    """Get all active crypto wallets for deposits"""
    wallets = await CryptoWalletService.get_all_active(db)
    return wallets


# ============== USER DEPOSITS ==============

@router.post("", response_model=DepositResponse, status_code=status.HTTP_201_CREATED)
async def create_deposit(
    deposit_data: DepositCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Create a new deposit request"""
    try:
        deposit = await DepositService.create(db, current_user, deposit_data)
        return deposit
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("", response_model=List[DepositResponse])
async def get_my_deposits(
    status: Optional[TransactionStatus] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get current user's deposits"""
    deposits = await DepositService.get_user_deposits(
        db, current_user.id, status=status, skip=skip, limit=limit
    )
    return deposits


@router.get("/{deposit_id}", response_model=DepositResponse)
async def get_deposit(
    deposit_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get specific deposit"""
    deposit = await DepositService.get_by_id(db, deposit_id)
    if not deposit or deposit.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deposit not found"
        )
    return deposit

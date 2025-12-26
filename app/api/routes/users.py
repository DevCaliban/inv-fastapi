from typing import List

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_session
from app.schemas import (
    UserResponse, UserUpdate, UserProfileResponse, WalletResponse,
    TransactionResponse, UserDashboard
)
from app.services import UserService, WalletService, TransactionService, InvestmentService
from app.services.stock_service import StockHoldingService
from app.api.dependencies import get_current_user
from app.models import User

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/profile", response_model=UserProfileResponse)
async def get_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get current user profile with wallet and referral info"""
    user = await UserService.get_by_id(db, current_user.id)
    referrals_count = await UserService.get_referrals_count(db, current_user.id)
    
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        username=user.username,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role,
        is_active=user.is_active,
        is_verified=user.is_verified,
        referral_code=user.referral_code,
        created_at=user.created_at,
        wallet=user.wallet,
        referrals_count=referrals_count
    )


@router.put("/profile", response_model=UserResponse)
async def update_profile(
    user_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Update current user profile"""
    user = await UserService.update(db, current_user, user_data)
    return user


@router.get("/wallet", response_model=WalletResponse)
async def get_wallet(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get current user wallet"""
    wallet = await WalletService.get_by_user_id(db, current_user.id)
    if not wallet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wallet not found"
        )
    return wallet


@router.get("/transactions", response_model=List[TransactionResponse])
async def get_transactions(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get current user transactions"""
    transactions = await TransactionService.get_user_transactions(
        db, current_user.id, skip=skip, limit=limit
    )
    return transactions


@router.get("/dashboard", response_model=UserDashboard)
async def get_dashboard(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get user dashboard data"""
    wallet = await WalletService.get_by_user_id(db, current_user.id)
    active_investments = await InvestmentService.count_active_investments(db, current_user.id)
    total_active_value = await InvestmentService.sum_active_investments(db, current_user.id)
    portfolio_value = await StockHoldingService.get_portfolio_value(db, current_user.id)
    recent_transactions = await TransactionService.get_recent_transactions(db, current_user.id, 10)
    
    # Calculate pending earnings
    from app.models import Investment, InvestmentStatus
    from sqlalchemy import select
    result = await db.execute(
        select(Investment)
        .where(
            Investment.user_id == current_user.id,
            Investment.status == InvestmentStatus.ACTIVE
        )
    )
    active_invs = result.scalars().all()
    pending_earnings = sum(
        (inv.expected_return - inv.amount - inv.current_earnings) for inv in active_invs
    )
    
    return UserDashboard(
        wallet=wallet,
        active_investments_count=active_investments,
        total_active_investments_value=total_active_value,
        total_pending_earnings=pending_earnings,
        stock_portfolio_value=portfolio_value,
        recent_transactions=recent_transactions
    )


@router.get("/referrals", response_model=List[UserResponse])
async def get_referrals(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get users referred by current user"""
    from sqlalchemy import select
    from app.models import User as UserModel
    
    result = await db.execute(
        select(UserModel)
        .where(UserModel.referred_by_id == current_user.id)
        .offset(skip)
        .limit(limit)
        .order_by(UserModel.created_at.desc())
    )
    return list(result.scalars().all())

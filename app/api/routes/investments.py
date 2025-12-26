from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_session
from app.schemas import (
    InvestmentPlanResponse, InvestmentCreate, InvestmentResponse,
    InvestmentEarningResponse
)
from app.services import InvestmentPlanService, InvestmentService
from app.api.dependencies import get_current_user
from app.models import User, InvestmentStatus

router = APIRouter(prefix="/investments", tags=["Investments"])


# ============== INVESTMENT PLANS ==============

@router.get("/plans", response_model=List[InvestmentPlanResponse])
async def get_investment_plans(
    db: AsyncSession = Depends(get_async_session)
):
    """Get all active investment plans"""
    plans = await InvestmentPlanService.get_all_active(db)
    return plans


@router.get("/plans/{plan_id}", response_model=InvestmentPlanResponse)
async def get_investment_plan(
    plan_id: str,
    db: AsyncSession = Depends(get_async_session)
):
    """Get investment plan by ID"""
    plan = await InvestmentPlanService.get_by_id(db, plan_id)
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Investment plan not found"
        )
    return plan


# ============== USER INVESTMENTS ==============

@router.post("", response_model=InvestmentResponse, status_code=status.HTTP_201_CREATED)
async def create_investment(
    investment_data: InvestmentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Create a new investment"""
    try:
        investment = await InvestmentService.create(db, current_user, investment_data)
        return investment
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("", response_model=List[InvestmentResponse])
async def get_my_investments(
    status: Optional[InvestmentStatus] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get current user's investments"""
    investments = await InvestmentService.get_user_investments(
        db, current_user.id, status=status, skip=skip, limit=limit
    )
    return investments


@router.get("/{investment_id}", response_model=InvestmentResponse)
async def get_investment(
    investment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get specific investment"""
    investment = await InvestmentService.get_by_id(db, investment_id)
    if not investment or investment.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Investment not found"
        )
    return investment


@router.get("/{investment_id}/earnings", response_model=List[InvestmentEarningResponse])
async def get_investment_earnings(
    investment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get earnings history for an investment"""
    investment = await InvestmentService.get_by_id(db, investment_id)
    if not investment or investment.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Investment not found"
        )
    
    earnings = await InvestmentService.get_investment_earnings(db, investment_id)
    return earnings

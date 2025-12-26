from typing import List, Optional

from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_session
from app.schemas import (
    # User
    UserResponse,
    # Investment Plans
    InvestmentPlanCreate, InvestmentPlanUpdate, InvestmentPlanResponse,
    # Crypto Wallets
    CryptoWalletCreate, CryptoWalletUpdate, CryptoWalletResponse,
    # Deposits
    DepositResponse, DepositConfirm,
    # Withdrawals
    WithdrawalResponse, WithdrawalProcess,
    # Stocks
    StockCreate, StockUpdate, StockResponse,
    # Dashboard
    AdminDashboard
)
from app.services import (
    UserService, InvestmentPlanService, InvestmentService,
    CryptoWalletService, DepositService, WithdrawalService
)
from app.services.stock_service import StockService
from app.api.dependencies import get_current_admin
from app.models import User, UserRole

router = APIRouter(prefix="/admin", tags=["Admin"])


# ============== DASHBOARD ==============

@router.get("/dashboard", response_model=AdminDashboard)
async def get_admin_dashboard(
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Get admin dashboard statistics"""
    total_users = await UserService.count_users(db)
    total_deposits = await DepositService.sum_confirmed(db)
    total_withdrawals = await WithdrawalService.sum_completed(db)
    total_investments = await InvestmentService.sum_active_investments(db)
    pending_deposits = await DepositService.count_pending(db)
    pending_withdrawals = await WithdrawalService.count_pending(db)
    active_investments = await InvestmentService.count_active_investments(db)
    total_stocks = await StockService.count_stocks(db)
    
    return AdminDashboard(
        total_users=total_users,
        total_deposits=total_deposits,
        total_withdrawals=total_withdrawals,
        total_investments=total_investments,
        pending_deposits_count=pending_deposits,
        pending_withdrawals_count=pending_withdrawals,
        active_investments_count=active_investments,
        total_stocks=total_stocks
    )


# ============== USERS MANAGEMENT ==============

@router.get("/users", response_model=List[UserResponse])
async def get_all_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    role: Optional[UserRole] = None,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Get all users"""
    users = await UserService.get_all_users(db, skip=skip, limit=limit, role=role)
    return users


@router.get("/users/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: str,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Get user by ID"""
    user = await UserService.get_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return user


@router.put("/users/{user_id}/role")
async def update_user_role(
    user_id: str,
    role: UserRole,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Update user role"""
    user = await UserService.get_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Only super admin can create other admins
    if role in [UserRole.ADMIN, UserRole.SUPER_ADMIN] and current_admin.role != UserRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only super admin can assign admin roles"
        )
    
    user = await UserService.set_role(db, user, role)
    return {"message": "Role updated", "user": UserResponse.model_validate(user)}


@router.put("/users/{user_id}/toggle-active")
async def toggle_user_active(
    user_id: str,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Toggle user active status"""
    user = await UserService.get_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    user = await UserService.toggle_active(db, user)
    return {"message": f"User {'activated' if user.is_active else 'deactivated'}", "is_active": user.is_active}


# ============== INVESTMENT PLANS ==============

@router.post("/investment-plans", response_model=InvestmentPlanResponse, status_code=status.HTTP_201_CREATED)
async def create_investment_plan(
    plan_data: InvestmentPlanCreate,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Create a new investment plan"""
    plan = await InvestmentPlanService.create(db, plan_data)
    return plan


@router.get("/investment-plans", response_model=List[InvestmentPlanResponse])
async def get_all_investment_plans(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Get all investment plans"""
    plans = await InvestmentPlanService.get_all(db, skip=skip, limit=limit)
    return plans


@router.put("/investment-plans/{plan_id}", response_model=InvestmentPlanResponse)
async def update_investment_plan(
    plan_id: str,
    plan_data: InvestmentPlanUpdate,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Update investment plan"""
    plan = await InvestmentPlanService.get_by_id(db, plan_id)
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Investment plan not found"
        )
    
    plan = await InvestmentPlanService.update(db, plan, plan_data)
    return plan


@router.delete("/investment-plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_investment_plan(
    plan_id: str,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Delete investment plan"""
    plan = await InvestmentPlanService.get_by_id(db, plan_id)
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Investment plan not found"
        )
    
    try:
        await InvestmentPlanService.delete(db, plan)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ============== CRYPTO WALLETS ==============

@router.post("/crypto-wallets", response_model=CryptoWalletResponse, status_code=status.HTTP_201_CREATED)
async def create_crypto_wallet(
    wallet_data: CryptoWalletCreate,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Create a new admin crypto wallet for deposits"""
    wallet = await CryptoWalletService.create(db, wallet_data)
    return wallet


@router.get("/crypto-wallets", response_model=List[CryptoWalletResponse])
async def get_all_crypto_wallets(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Get all crypto wallets"""
    wallets = await CryptoWalletService.get_all(db, skip=skip, limit=limit)
    return wallets


@router.put("/crypto-wallets/{wallet_id}", response_model=CryptoWalletResponse)
async def update_crypto_wallet(
    wallet_id: str,
    wallet_data: CryptoWalletUpdate,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Update crypto wallet"""
    wallet = await CryptoWalletService.get_by_id(db, wallet_id)
    if not wallet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crypto wallet not found"
        )
    
    wallet = await CryptoWalletService.update(db, wallet, wallet_data)
    return wallet


@router.delete("/crypto-wallets/{wallet_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_crypto_wallet(
    wallet_id: str,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Delete crypto wallet"""
    wallet = await CryptoWalletService.get_by_id(db, wallet_id)
    if not wallet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crypto wallet not found"
        )
    
    await CryptoWalletService.delete(db, wallet)


# ============== DEPOSITS MANAGEMENT ==============

@router.get("/deposits", response_model=List[DepositResponse])
async def get_pending_deposits(
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Get all pending deposits"""
    deposits = await DepositService.get_pending_deposits(db)
    return deposits


@router.put("/deposits/{deposit_id}/confirm", response_model=DepositResponse)
async def confirm_deposit(
    deposit_id: str,
    confirm_data: DepositConfirm,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Confirm a deposit"""
    deposit = await DepositService.get_by_id(db, deposit_id)
    if not deposit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deposit not found"
        )
    
    try:
        deposit = await DepositService.confirm(db, deposit, confirm_data.admin_note)
        return deposit
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.put("/deposits/{deposit_id}/reject", response_model=DepositResponse)
async def reject_deposit(
    deposit_id: str,
    confirm_data: DepositConfirm,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Reject a deposit"""
    deposit = await DepositService.get_by_id(db, deposit_id)
    if not deposit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deposit not found"
        )
    
    try:
        deposit = await DepositService.reject(db, deposit, confirm_data.admin_note)
        return deposit
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ============== WITHDRAWALS MANAGEMENT ==============

@router.get("/withdrawals", response_model=List[WithdrawalResponse])
async def get_pending_withdrawals(
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Get all pending withdrawals"""
    withdrawals = await WithdrawalService.get_pending_withdrawals(db)
    return withdrawals


@router.put("/withdrawals/{withdrawal_id}/process", response_model=WithdrawalResponse)
async def process_withdrawal(
    withdrawal_id: str,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Mark withdrawal as processing"""
    withdrawal = await WithdrawalService.get_by_id(db, withdrawal_id)
    if not withdrawal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Withdrawal not found"
        )
    
    try:
        withdrawal = await WithdrawalService.process(db, withdrawal)
        return withdrawal
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.put("/withdrawals/{withdrawal_id}/complete", response_model=WithdrawalResponse)
async def complete_withdrawal(
    withdrawal_id: str,
    process_data: WithdrawalProcess,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Complete a withdrawal"""
    withdrawal = await WithdrawalService.get_by_id(db, withdrawal_id)
    if not withdrawal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Withdrawal not found"
        )
    
    try:
        withdrawal = await WithdrawalService.complete(
            db, withdrawal, process_data.tx_hash, process_data.admin_note
        )
        return withdrawal
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.put("/withdrawals/{withdrawal_id}/reject", response_model=WithdrawalResponse)
async def reject_withdrawal(
    withdrawal_id: str,
    process_data: WithdrawalProcess,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Reject a withdrawal (refunds user)"""
    withdrawal = await WithdrawalService.get_by_id(db, withdrawal_id)
    if not withdrawal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Withdrawal not found"
        )
    
    try:
        withdrawal = await WithdrawalService.reject(db, withdrawal, process_data.admin_note)
        return withdrawal
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ============== STOCKS MANAGEMENT ==============

@router.post("/stocks", response_model=StockResponse, status_code=status.HTTP_201_CREATED)
async def create_stock(
    stock_data: StockCreate,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Create a new stock"""
    try:
        stock = await StockService.create(db, stock_data)
        return stock
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/stocks", response_model=List[StockResponse])
async def get_all_stocks_admin(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Get all stocks (including inactive)"""
    stocks = await StockService.get_all(db, skip=skip, limit=limit, active_only=False)
    return stocks


@router.put("/stocks/{stock_id}", response_model=StockResponse)
async def update_stock(
    stock_id: str,
    stock_data: StockUpdate,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Update stock"""
    stock = await StockService.get_by_id(db, stock_id)
    if not stock:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stock not found"
        )
    
    stock = await StockService.update(db, stock, stock_data)
    return stock


@router.put("/stocks/{stock_id}/price")
async def update_stock_price(
    stock_id: str,
    new_price: Decimal,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Update stock price"""
    stock = await StockService.get_by_id(db, stock_id)
    if not stock:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stock not found"
        )
    
    stock = await StockService.update_price(db, stock, new_price)
    return {"message": "Price updated", "stock": StockResponse.model_validate(stock)}


@router.delete("/stocks/{stock_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_stock(
    stock_id: str,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Delete stock"""
    stock = await StockService.get_by_id(db, stock_id)
    if not stock:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stock not found"
        )
    
    try:
        await StockService.delete(db, stock)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ============== MANUAL EARNINGS CALCULATION ==============

@router.post("/calculate-earnings")
async def trigger_earnings_calculation(
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Manually trigger earnings calculation"""
    processed = await InvestmentService.calculate_and_credit_earnings(db)
    return {"message": f"Processed {processed} investments"}

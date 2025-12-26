from datetime import datetime
from decimal import Decimal
from typing import Optional, List

from pydantic import BaseModel, EmailStr, Field, field_validator
from app.models import (
    UserRole, TransactionType, TransactionStatus,
    InvestmentStatus, WithdrawalStatus, StockOrderType, StockOrderStatus
)


# ============== AUTH SCHEMAS ==============

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: Optional[str] = None
    username: Optional[str] = None


class RefreshTokenRequest(BaseModel):
    refresh_token: str


# ============== USER SCHEMAS ==============

class UserBase(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    full_name: Optional[str] = None
    phone: Optional[str] = None


class UserCreate(UserBase):
    password: str = Field(..., min_length=8)
    referral_code: Optional[str] = None  # Code of referrer


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None


class UserResponse(UserBase):
    id: str
    role: UserRole
    is_active: bool
    is_verified: bool
    referral_code: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class UserProfileResponse(UserResponse):
    wallet: Optional["WalletResponse"] = None
    referred_by: Optional["UserResponse"] = None
    referrals_count: int = 0


# ============== WALLET SCHEMAS ==============

class WalletResponse(BaseModel):
    id: str
    balance: Decimal
    total_deposited: Decimal
    total_withdrawn: Decimal
    total_invested: Decimal
    total_earnings: Decimal
    
    class Config:
        from_attributes = True


# ============== INVESTMENT PLAN SCHEMAS ==============

class InvestmentPlanBase(BaseModel):
    name: str = Field(..., max_length=100)
    description: Optional[str] = None
    min_amount: Decimal = Field(..., gt=0)
    max_amount: Decimal = Field(..., gt=0)
    daily_return_rate: Decimal = Field(..., ge=0, le=100)
    duration_days: int = Field(..., gt=0)
    total_return_rate: Decimal = Field(..., ge=0)
    referral_bonus_rate: Decimal = Field(default=Decimal("0.05"), ge=0, le=1)


class InvestmentPlanCreate(InvestmentPlanBase):
    pass


class InvestmentPlanUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    min_amount: Optional[Decimal] = None
    max_amount: Optional[Decimal] = None
    daily_return_rate: Optional[Decimal] = None
    duration_days: Optional[int] = None
    total_return_rate: Optional[Decimal] = None
    referral_bonus_rate: Optional[Decimal] = None
    is_active: Optional[bool] = None


class InvestmentPlanResponse(InvestmentPlanBase):
    id: str
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


# ============== INVESTMENT SCHEMAS ==============

class InvestmentCreate(BaseModel):
    plan_id: str
    amount: Decimal = Field(..., gt=0)


class InvestmentResponse(BaseModel):
    id: str
    plan_id: str
    amount: Decimal
    expected_return: Decimal
    current_earnings: Decimal
    daily_earning: Decimal
    status: InvestmentStatus
    start_date: datetime
    end_date: datetime
    last_earning_date: Optional[datetime]
    created_at: datetime
    plan: Optional[InvestmentPlanResponse] = None
    
    class Config:
        from_attributes = True


class InvestmentEarningResponse(BaseModel):
    id: str
    investment_id: str
    amount: Decimal
    earning_date: datetime
    created_at: datetime
    
    class Config:
        from_attributes = True


# ============== CRYPTO WALLET SCHEMAS (Admin) ==============

class CryptoWalletBase(BaseModel):
    symbol: str = Field(..., max_length=20)
    network: str = Field(..., max_length=50)
    wallet_address: str = Field(..., max_length=255)
    name: Optional[str] = None


class CryptoWalletCreate(CryptoWalletBase):
    pass


class CryptoWalletUpdate(BaseModel):
    symbol: Optional[str] = None
    network: Optional[str] = None
    wallet_address: Optional[str] = None
    name: Optional[str] = None
    is_active: Optional[bool] = None


class CryptoWalletResponse(CryptoWalletBase):
    id: str
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


# ============== DEPOSIT SCHEMAS ==============

class DepositCreate(BaseModel):
    crypto_wallet_id: str
    amount: Decimal = Field(..., gt=0)
    amount_usd: Decimal = Field(..., gt=0)
    tx_hash: Optional[str] = None


class DepositResponse(BaseModel):
    id: str
    user_id: str
    crypto_wallet_id: str
    amount: Decimal
    amount_usd: Decimal
    tx_hash: Optional[str]
    status: TransactionStatus
    confirmed_at: Optional[datetime]
    admin_note: Optional[str]
    created_at: datetime
    crypto_wallet: Optional[CryptoWalletResponse] = None
    
    class Config:
        from_attributes = True


class DepositConfirm(BaseModel):
    admin_note: Optional[str] = None


# ============== WITHDRAWAL WALLET SCHEMAS ==============

class WithdrawalWalletBase(BaseModel):
    symbol: str = Field(..., max_length=20)
    network: str = Field(..., max_length=50)
    wallet_address: str = Field(..., max_length=255)
    label: Optional[str] = None


class WithdrawalWalletCreate(WithdrawalWalletBase):
    is_default: bool = False


class WithdrawalWalletUpdate(BaseModel):
    symbol: Optional[str] = None
    network: Optional[str] = None
    wallet_address: Optional[str] = None
    label: Optional[str] = None
    is_default: Optional[bool] = None


class WithdrawalWalletResponse(WithdrawalWalletBase):
    id: str
    is_default: bool
    is_verified: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


# ============== WITHDRAWAL SCHEMAS ==============

class WithdrawalCreate(BaseModel):
    withdrawal_wallet_id: str
    amount: Decimal = Field(..., gt=0)


class WithdrawalResponse(BaseModel):
    id: str
    user_id: str
    withdrawal_wallet_id: str
    amount: Decimal
    fee: Decimal
    net_amount: Decimal
    tx_hash: Optional[str]
    status: WithdrawalStatus
    processed_at: Optional[datetime]
    admin_note: Optional[str]
    created_at: datetime
    withdrawal_wallet: Optional[WithdrawalWalletResponse] = None
    
    class Config:
        from_attributes = True


class WithdrawalProcess(BaseModel):
    tx_hash: Optional[str] = None
    admin_note: Optional[str] = None


# ============== TRANSACTION SCHEMAS ==============

class TransactionResponse(BaseModel):
    id: str
    user_id: str
    type: TransactionType
    amount: Decimal
    balance_before: Decimal
    balance_after: Decimal
    reference_id: Optional[str]
    description: Optional[str]
    status: TransactionStatus
    created_at: datetime
    
    class Config:
        from_attributes = True


# ============== STOCK SCHEMAS ==============

class StockBase(BaseModel):
    symbol: str = Field(..., max_length=20)
    name: str = Field(..., max_length=255)
    description: Optional[str] = None
    current_price: Decimal = Field(..., gt=0)
    total_shares: int = Field(..., gt=0)
    logo_url: Optional[str] = None


class StockCreate(StockBase):
    pass


class StockUpdate(BaseModel):
    symbol: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    current_price: Optional[Decimal] = None
    total_shares: Optional[int] = None
    available_shares: Optional[int] = None
    logo_url: Optional[str] = None
    is_active: Optional[bool] = None


class StockResponse(StockBase):
    id: str
    previous_price: Decimal
    available_shares: int
    market_cap: Decimal
    daily_change: Decimal
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


class StockPriceHistoryResponse(BaseModel):
    id: str
    stock_id: str
    open_price: Decimal
    close_price: Decimal
    high_price: Decimal
    low_price: Decimal
    volume: int
    recorded_at: datetime
    
    class Config:
        from_attributes = True


# ============== STOCK HOLDING SCHEMAS ==============

class StockHoldingResponse(BaseModel):
    id: str
    user_id: str
    stock_id: str
    quantity: int
    average_buy_price: Decimal
    total_invested: Decimal
    current_value: Optional[Decimal] = None
    profit_loss: Optional[Decimal] = None
    profit_loss_percentage: Optional[Decimal] = None
    stock: Optional[StockResponse] = None
    
    class Config:
        from_attributes = True


# ============== STOCK ORDER SCHEMAS ==============

class StockOrderCreate(BaseModel):
    stock_id: str
    order_type: StockOrderType
    quantity: int = Field(..., gt=0)


class StockOrderResponse(BaseModel):
    id: str
    user_id: str
    stock_id: str
    order_type: StockOrderType
    quantity: int
    price_per_share: Decimal
    total_amount: Decimal
    status: StockOrderStatus
    executed_at: Optional[datetime]
    created_at: datetime
    stock: Optional[StockResponse] = None
    
    class Config:
        from_attributes = True


# ============== DASHBOARD SCHEMAS ==============

class UserDashboard(BaseModel):
    wallet: WalletResponse
    active_investments_count: int
    total_active_investments_value: Decimal
    total_pending_earnings: Decimal
    stock_portfolio_value: Decimal
    recent_transactions: List[TransactionResponse]


class AdminDashboard(BaseModel):
    total_users: int
    total_deposits: Decimal
    total_withdrawals: Decimal
    total_investments: Decimal
    pending_deposits_count: int
    pending_withdrawals_count: int
    active_investments_count: int
    total_stocks: int


# ============== PAGINATION ==============

class PaginatedResponse(BaseModel):
    items: List
    total: int
    page: int
    page_size: int
    total_pages: int


# Update forward references
UserProfileResponse.model_rebuild()

import uuid
from datetime import datetime
from decimal import Decimal
from enum import Enum as PyEnum
from typing import Optional, List

from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime, ForeignKey,
    Text, Numeric, Enum, Index, UniqueConstraint, CheckConstraint
)
from sqlalchemy.orm import relationship, Mapped, mapped_column
from app.database.connection import Base


def generate_uuid() -> str:
    """Generate a new UUID string"""
    return str(uuid.uuid4())


# ============== ENUMS ==============

class UserRole(str, PyEnum):
    USER = "user"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"


class TransactionType(str, PyEnum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    INVESTMENT = "investment"
    EARNING = "earning"
    STOCK_PURCHASE = "stock_purchase"
    STOCK_SALE = "stock_sale"
    REFERRAL_BONUS = "referral_bonus"


class TransactionStatus(str, PyEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class InvestmentStatus(str, PyEnum):
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class WithdrawalStatus(str, PyEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    REJECTED = "rejected"


class StockOrderType(str, PyEnum):
    BUY = "buy"
    SELL = "sell"


class StockOrderStatus(str, PyEnum):
    PENDING = "pending"
    EXECUTED = "executed"
    CANCELLED = "cancelled"


# ============== MODELS ==============

class User(Base):
    __tablename__ = "users"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[Optional[str]] = mapped_column(String(255))
    phone: Mapped[Optional[str]] = mapped_column(String(50))
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.USER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    referral_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    referred_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login: Mapped[Optional[datetime]] = mapped_column(DateTime)
    
    # Relationships
    wallet: Mapped["Wallet"] = relationship("Wallet", back_populates="user", uselist=False, cascade="all, delete-orphan")
    investments: Mapped[List["Investment"]] = relationship("Investment", back_populates="user", cascade="all, delete-orphan")
    transactions: Mapped[List["Transaction"]] = relationship("Transaction", back_populates="user", cascade="all, delete-orphan")
    withdrawal_wallets: Mapped[List["WithdrawalWallet"]] = relationship("WithdrawalWallet", back_populates="user", cascade="all, delete-orphan")
    withdrawals: Mapped[List["Withdrawal"]] = relationship("Withdrawal", back_populates="user", cascade="all, delete-orphan")
    deposits: Mapped[List["Deposit"]] = relationship("Deposit", back_populates="user", cascade="all, delete-orphan")
    stock_holdings: Mapped[List["StockHolding"]] = relationship("StockHolding", back_populates="user", cascade="all, delete-orphan")
    stock_orders: Mapped[List["StockOrder"]] = relationship("StockOrder", back_populates="user", cascade="all, delete-orphan")
    referrals: Mapped[List["User"]] = relationship("User", backref="referred_by", remote_side=[id])
    
    def __repr__(self):
        return f"<User {self.username}>"


class Wallet(Base):
    __tablename__ = "wallets"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), unique=True, nullable=False)
    balance: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0.00000000"))
    total_deposited: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0.00000000"))
    total_withdrawn: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0.00000000"))
    total_invested: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0.00000000"))
    total_earnings: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0.00000000"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="wallet")
    
    def __repr__(self):
        return f"<Wallet {self.user_id} - Balance: {self.balance}>"


class InvestmentPlan(Base):
    __tablename__ = "investment_plans"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    min_amount: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    max_amount: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    daily_return_rate: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)  # Daily percentage
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)  # Duration in days
    total_return_rate: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)  # Total percentage return
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    referral_bonus_rate: Mapped[Decimal] = mapped_column(Numeric(10, 6), default=Decimal("0.05"))  # 5% referral bonus
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    investments: Mapped[List["Investment"]] = relationship("Investment", back_populates="plan")
    
    def __repr__(self):
        return f"<InvestmentPlan {self.name}>"


class Investment(Base):
    __tablename__ = "investments"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    plan_id: Mapped[str] = mapped_column(String(36), ForeignKey("investment_plans.id"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    expected_return: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    current_earnings: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0.00000000"))
    daily_earning: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    status: Mapped[InvestmentStatus] = mapped_column(Enum(InvestmentStatus), default=InvestmentStatus.ACTIVE)
    start_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    end_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    last_earning_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="investments")
    plan: Mapped["InvestmentPlan"] = relationship("InvestmentPlan", back_populates="investments")
    earnings: Mapped[List["InvestmentEarning"]] = relationship("InvestmentEarning", back_populates="investment", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("idx_investment_status", "status"),
        Index("idx_investment_user_status", "user_id", "status"),
    )
    
    def __repr__(self):
        return f"<Investment {self.id} - {self.amount}>"


class InvestmentEarning(Base):
    __tablename__ = "investment_earnings"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    investment_id: Mapped[str] = mapped_column(String(36), ForeignKey("investments.id"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    earning_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    investment: Mapped["Investment"] = relationship("Investment", back_populates="earnings")
    
    __table_args__ = (
        Index("idx_earning_investment", "investment_id"),
        Index("idx_earning_date", "earning_date"),
    )


class CryptoWallet(Base):
    """Admin's crypto wallets for receiving payments"""
    __tablename__ = "crypto_wallets"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # BTC, ETH, USDT, etc.
    network: Mapped[str] = mapped_column(String(50), nullable=False)  # ERC20, TRC20, BEP20, etc.
    wallet_address: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(100))  # Display name
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    deposits: Mapped[List["Deposit"]] = relationship("Deposit", back_populates="crypto_wallet")
    
    __table_args__ = (
        UniqueConstraint("symbol", "network", "wallet_address", name="uq_crypto_wallet"),
    )
    
    def __repr__(self):
        return f"<CryptoWallet {self.symbol} - {self.network}>"


class Deposit(Base):
    __tablename__ = "deposits"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    crypto_wallet_id: Mapped[str] = mapped_column(String(36), ForeignKey("crypto_wallets.id"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    amount_usd: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)  # USD equivalent
    tx_hash: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[TransactionStatus] = mapped_column(Enum(TransactionStatus), default=TransactionStatus.PENDING)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    admin_note: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="deposits")
    crypto_wallet: Mapped["CryptoWallet"] = relationship("CryptoWallet", back_populates="deposits")
    
    __table_args__ = (
        Index("idx_deposit_user", "user_id"),
        Index("idx_deposit_status", "status"),
    )


class WithdrawalWallet(Base):
    """User's withdrawal wallets"""
    __tablename__ = "withdrawal_wallets"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    network: Mapped[str] = mapped_column(String(50), nullable=False)
    wallet_address: Mapped[str] = mapped_column(String(255), nullable=False)
    label: Mapped[Optional[str]] = mapped_column(String(100))  # User's label
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="withdrawal_wallets")
    withdrawals: Mapped[List["Withdrawal"]] = relationship("Withdrawal", back_populates="withdrawal_wallet")
    
    __table_args__ = (
        Index("idx_withdrawal_wallet_user", "user_id"),
    )


class Withdrawal(Base):
    __tablename__ = "withdrawals"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    withdrawal_wallet_id: Mapped[str] = mapped_column(String(36), ForeignKey("withdrawal_wallets.id"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    fee: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0.00000000"))
    net_amount: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    tx_hash: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[WithdrawalStatus] = mapped_column(Enum(WithdrawalStatus), default=WithdrawalStatus.PENDING)
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    admin_note: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="withdrawals")
    withdrawal_wallet: Mapped["WithdrawalWallet"] = relationship("WithdrawalWallet", back_populates="withdrawals")
    
    __table_args__ = (
        Index("idx_withdrawal_user", "user_id"),
        Index("idx_withdrawal_status", "status"),
    )


class Transaction(Base):
    __tablename__ = "transactions"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    type: Mapped[TransactionType] = mapped_column(Enum(TransactionType), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    balance_before: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    reference_id: Mapped[Optional[str]] = mapped_column(String(36))  # Reference to related entity
    description: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[TransactionStatus] = mapped_column(Enum(TransactionStatus), default=TransactionStatus.CONFIRMED)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="transactions")
    
    __table_args__ = (
        Index("idx_transaction_user", "user_id"),
        Index("idx_transaction_type", "type"),
        Index("idx_transaction_created", "created_at"),
    )


# ============== STOCK MODELS ==============

class Stock(Base):
    """Admin-created stocks available for trading"""
    __tablename__ = "stocks"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    symbol: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    current_price: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    previous_price: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    total_shares: Mapped[int] = mapped_column(Integer, nullable=False)
    available_shares: Mapped[int] = mapped_column(Integer, nullable=False)
    market_cap: Mapped[Decimal] = mapped_column(Numeric(30, 8), default=Decimal("0.00000000"))
    daily_change: Mapped[Decimal] = mapped_column(Numeric(10, 6), default=Decimal("0.000000"))  # Percentage
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    logo_url: Mapped[Optional[str]] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    holdings: Mapped[List["StockHolding"]] = relationship("StockHolding", back_populates="stock")
    orders: Mapped[List["StockOrder"]] = relationship("StockOrder", back_populates="stock")
    price_history: Mapped[List["StockPriceHistory"]] = relationship("StockPriceHistory", back_populates="stock", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Stock {self.symbol} - {self.name}>"


class StockHolding(Base):
    """User's stock holdings"""
    __tablename__ = "stock_holdings"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    stock_id: Mapped[str] = mapped_column(String(36), ForeignKey("stocks.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    average_buy_price: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    total_invested: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=Decimal("0.00000000"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="stock_holdings")
    stock: Mapped["Stock"] = relationship("Stock", back_populates="holdings")
    
    __table_args__ = (
        UniqueConstraint("user_id", "stock_id", name="uq_user_stock_holding"),
        Index("idx_holding_user", "user_id"),
    )


class StockOrder(Base):
    """Stock buy/sell orders"""
    __tablename__ = "stock_orders"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    stock_id: Mapped[str] = mapped_column(String(36), ForeignKey("stocks.id"), nullable=False)
    order_type: Mapped[StockOrderType] = mapped_column(Enum(StockOrderType), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    price_per_share: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    status: Mapped[StockOrderStatus] = mapped_column(Enum(StockOrderStatus), default=StockOrderStatus.PENDING)
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="stock_orders")
    stock: Mapped["Stock"] = relationship("Stock", back_populates="orders")
    
    __table_args__ = (
        Index("idx_order_user", "user_id"),
        Index("idx_order_stock", "stock_id"),
        Index("idx_order_status", "status"),
    )


class StockPriceHistory(Base):
    """Historical stock prices for charts"""
    __tablename__ = "stock_price_history"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    stock_id: Mapped[str] = mapped_column(String(36), ForeignKey("stocks.id"), nullable=False)
    open_price: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    close_price: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    high_price: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    low_price: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    volume: Mapped[int] = mapped_column(Integer, default=0)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    
    # Relationships
    stock: Mapped["Stock"] = relationship("Stock", back_populates="price_history")
    
    __table_args__ = (
        Index("idx_price_history_stock", "stock_id"),
        Index("idx_price_history_date", "recorded_at"),
    )


# ============== SYSTEM SETTINGS ==============

class SystemSetting(Base):
    __tablename__ = "system_settings"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

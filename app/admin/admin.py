from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request
from starlette.responses import RedirectResponse
from typing import Optional, Any
from datetime import datetime
from decimal import Decimal

from app.core.config import settings
from app.core.security import verify_password
from app.database import sync_engine, SyncSessionLocal
from app.models import (
    User, Wallet, InvestmentPlan, Investment, InvestmentEarning,
    CryptoWallet, Deposit, WithdrawalWallet, Withdrawal, Transaction,
    Stock, StockHolding, StockOrder, StockPriceHistory, SystemSetting,
    TransactionStatus, WithdrawalStatus, TransactionType
)


class AdminAuth(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        form = await request.form()
        username = form.get("username")
        password = form.get("password")
        
        # Check against settings
        if username == settings.ADMIN_USERNAME and password == settings.ADMIN_PASSWORD:
            request.session.update({"token": "admin-session-token"})
            return True
        
        # Check database for admin users
        from sqlalchemy import select
        from app.models import UserRole
        
        with SyncSessionLocal() as db:
            result = db.execute(
                select(User).where(
                    (User.email == username) | (User.username == username)
                )
            )
            user = result.scalar_one_or_none()
            
            if user and user.role in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
                if verify_password(password, user.hashed_password):
                    request.session.update({"token": f"user-{user.id}"})
                    return True
        
        return False
    
    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True
    
    async def authenticate(self, request: Request) -> bool:
        token = request.session.get("token")
        if not token:
            return False
        return True


class UserAdmin(ModelView, model=User):
    column_list = [
        User.id, User.email, User.username, User.full_name,
        User.role, User.is_active, User.is_verified, User.created_at
    ]
    column_searchable_list = [User.email, User.username, User.full_name]
    column_sortable_list = [User.email, User.username, User.role, User.created_at]
    column_default_sort = [(User.created_at, True)]
    can_create = True
    can_edit = True
    can_delete = False
    can_view_details = True
    name = "User"
    name_plural = "Users"
    icon = "fa-solid fa-users"
    form_excluded_columns = [
        User.hashed_password, User.wallet, User.investments,
        User.transactions, User.withdrawal_wallets, User.withdrawals,
        User.stock_holdings, User.stock_orders, User.referrals, User.deposits
    ]


class WalletAdmin(ModelView, model=Wallet):
    column_list = [
        Wallet.id, Wallet.user_id, Wallet.balance,
        Wallet.total_deposited, Wallet.total_withdrawn,
        Wallet.total_invested, Wallet.total_earnings
    ]
    column_sortable_list = [Wallet.balance, Wallet.total_deposited]
    can_create = False
    can_edit = True
    can_delete = False
    can_view_details = True
    name = "Wallet"
    name_plural = "Wallets"
    icon = "fa-solid fa-wallet"


class InvestmentPlanAdmin(ModelView, model=InvestmentPlan):
    column_list = [
        InvestmentPlan.id, InvestmentPlan.name, InvestmentPlan.min_amount,
        InvestmentPlan.max_amount, InvestmentPlan.daily_return_rate,
        InvestmentPlan.duration_days, InvestmentPlan.total_return_rate,
        InvestmentPlan.is_active
    ]
    column_searchable_list = [InvestmentPlan.name]
    column_sortable_list = [
        InvestmentPlan.name, InvestmentPlan.min_amount,
        InvestmentPlan.daily_return_rate, InvestmentPlan.duration_days
    ]
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    name = "Investment Plan"
    name_plural = "Investment Plans"
    icon = "fa-solid fa-chart-line"
    form_excluded_columns = [InvestmentPlan.investments]


class InvestmentAdmin(ModelView, model=Investment):
    column_list = [
        Investment.id, Investment.user_id, Investment.plan_id,
        Investment.amount, Investment.expected_return, Investment.current_earnings,
        Investment.status, Investment.start_date, Investment.end_date
    ]
    column_sortable_list = [
        Investment.amount, Investment.status, Investment.start_date, Investment.end_date
    ]
    column_default_sort = [(Investment.created_at, True)]
    can_create = False
    can_edit = True
    can_delete = False
    can_view_details = True
    name = "Investment"
    name_plural = "Investments"
    icon = "fa-solid fa-money-bill-trend-up"
    form_excluded_columns = [Investment.earnings]


class InvestmentEarningAdmin(ModelView, model=InvestmentEarning):
    column_list = [
        InvestmentEarning.id, InvestmentEarning.investment_id,
        InvestmentEarning.amount, InvestmentEarning.earning_date
    ]
    column_sortable_list = [InvestmentEarning.amount, InvestmentEarning.earning_date]
    column_default_sort = [(InvestmentEarning.earning_date, True)]
    can_create = False
    can_edit = False
    can_delete = False
    can_view_details = True
    name = "Investment Earning"
    name_plural = "Investment Earnings"
    icon = "fa-solid fa-coins"


class CryptoWalletAdmin(ModelView, model=CryptoWallet):
    column_list = [
        CryptoWallet.id, CryptoWallet.symbol, CryptoWallet.network,
        CryptoWallet.wallet_address, CryptoWallet.name, CryptoWallet.is_active
    ]
    column_searchable_list = [CryptoWallet.symbol, CryptoWallet.wallet_address]
    column_sortable_list = [CryptoWallet.symbol, CryptoWallet.network]
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    name = "Crypto Wallet"
    name_plural = "Crypto Wallets"
    icon = "fa-brands fa-bitcoin"
    form_excluded_columns = [CryptoWallet.deposits]


class DepositAdmin(ModelView, model=Deposit):
    column_list = [
        Deposit.id, Deposit.user_id, Deposit.crypto_wallet_id,
        Deposit.amount, Deposit.amount_usd, Deposit.tx_hash,
        Deposit.status, Deposit.created_at
    ]
    column_searchable_list = [Deposit.tx_hash]
    column_sortable_list = [Deposit.amount, Deposit.status, Deposit.created_at]
    column_default_sort = [(Deposit.created_at, True)]
    can_create = False
    can_edit = True
    can_delete = False
    can_view_details = True
    name = "Deposit"
    name_plural = "Deposits"
    icon = "fa-solid fa-arrow-down"
    
    async def on_model_change(self, data: dict, model: Any, is_created: bool, request: Request) -> None:
        """Handle deposit status changes - credit wallet when confirmed"""
        if not is_created:
            # Get the new status from form data
            new_status = data.get("status")
            
            # Check if status is being changed to CONFIRMED
            if new_status == TransactionStatus.CONFIRMED:
                with SyncSessionLocal() as db:
                    from sqlalchemy import select
                    
                    # Check if deposit was not already confirmed
                    existing = db.execute(
                        select(Deposit).where(Deposit.id == model.id)
                    ).scalar_one_or_none()
                    
                    if existing and existing.status != TransactionStatus.CONFIRMED:
                        # Get user wallet
                        wallet = db.execute(
                            select(Wallet).where(Wallet.user_id == model.user_id)
                        ).scalar_one_or_none()
                        
                        if wallet:
                            # Credit the wallet
                            balance_before = wallet.balance
                            wallet.balance += model.amount_usd
                            wallet.total_deposited += model.amount_usd
                            
                            # Create transaction record
                            transaction = Transaction(
                                user_id=model.user_id,
                                type=TransactionType.DEPOSIT,
                                amount=model.amount_usd,
                                balance_before=balance_before,
                                balance_after=wallet.balance,
                                reference_id=str(model.id),
                                description="Deposit confirmed via admin",
                                status=TransactionStatus.CONFIRMED
                            )
                            db.add(transaction)
                            
                            # Update confirmed_at
                            data["confirmed_at"] = datetime.utcnow()
                            
                            db.commit()


class WithdrawalWalletAdmin(ModelView, model=WithdrawalWallet):
    column_list = [
        WithdrawalWallet.id, WithdrawalWallet.user_id, WithdrawalWallet.symbol,
        WithdrawalWallet.network, WithdrawalWallet.wallet_address,
        WithdrawalWallet.is_default, WithdrawalWallet.is_verified
    ]
    column_searchable_list = [WithdrawalWallet.wallet_address]
    column_sortable_list = [WithdrawalWallet.symbol, WithdrawalWallet.network]
    can_create = False
    can_edit = True
    can_delete = False
    can_view_details = True
    name = "Withdrawal Wallet"
    name_plural = "Withdrawal Wallets"
    icon = "fa-solid fa-wallet"
    form_excluded_columns = [WithdrawalWallet.withdrawals]


class WithdrawalAdmin(ModelView, model=Withdrawal):
    column_list = [
        Withdrawal.id, Withdrawal.user_id, Withdrawal.withdrawal_wallet_id,
        Withdrawal.amount, Withdrawal.fee, Withdrawal.net_amount,
        Withdrawal.tx_hash, Withdrawal.status, Withdrawal.created_at
    ]
    column_searchable_list = [Withdrawal.tx_hash]
    column_sortable_list = [Withdrawal.amount, Withdrawal.status, Withdrawal.created_at]
    column_default_sort = [(Withdrawal.created_at, True)]
    can_create = False
    can_edit = True
    can_delete = False
    can_view_details = True
    name = "Withdrawal"
    name_plural = "Withdrawals"
    icon = "fa-solid fa-arrow-up"
    
    async def on_model_change(self, data: dict, model: Any, is_created: bool, request: Request) -> None:
        """Handle withdrawal status changes - process wallet accordingly"""
        if not is_created:
            new_status = data.get("status")
            
            with SyncSessionLocal() as db:
                from sqlalchemy import select
                
                # Get existing withdrawal to check current status
                existing = db.execute(
                    select(Withdrawal).where(Withdrawal.id == model.id)
                ).scalar_one_or_none()
                
                if not existing:
                    return
                
                old_status = existing.status
                
                # Get user wallet
                wallet = db.execute(
                    select(Wallet).where(Wallet.user_id == model.user_id)
                ).scalar_one_or_none()
                
                if not wallet:
                    return
                
                # Handle COMPLETED status - funds already debited when withdrawal created
                if new_status == WithdrawalStatus.COMPLETED and old_status != WithdrawalStatus.COMPLETED:
                    # Update wallet totals
                    wallet.total_withdrawn += model.amount
                    data["processed_at"] = datetime.utcnow()
                    db.commit()
                
                # Handle REJECTED status - refund the user
                elif new_status == WithdrawalStatus.REJECTED and old_status not in [WithdrawalStatus.REJECTED, WithdrawalStatus.COMPLETED]:
                    # Refund to wallet
                    balance_before = wallet.balance
                    wallet.balance += model.amount
                    
                    # Create refund transaction
                    transaction = Transaction(
                        user_id=model.user_id,
                        type=TransactionType.DEPOSIT,
                        amount=model.amount,
                        balance_before=balance_before,
                        balance_after=wallet.balance,
                        reference_id=str(model.id),
                        description="Withdrawal rejected - refunded via admin",
                        status=TransactionStatus.CONFIRMED
                    )
                    db.add(transaction)
                    db.commit()


class TransactionAdmin(ModelView, model=Transaction):
    column_list = [
        Transaction.id, Transaction.user_id, Transaction.type,
        Transaction.amount, Transaction.balance_before, Transaction.balance_after,
        Transaction.status, Transaction.created_at
    ]
    column_sortable_list = [Transaction.type, Transaction.amount, Transaction.created_at]
    column_default_sort = [(Transaction.created_at, True)]
    can_create = False
    can_edit = False
    can_delete = False
    can_view_details = True
    name = "Transaction"
    name_plural = "Transactions"
    icon = "fa-solid fa-exchange-alt"


class StockAdmin(ModelView, model=Stock):
    column_list = [
        Stock.id, Stock.symbol, Stock.name, Stock.current_price,
        Stock.previous_price, Stock.daily_change, Stock.total_shares,
        Stock.available_shares, Stock.market_cap, Stock.is_active
    ]
    column_searchable_list = [Stock.symbol, Stock.name]
    column_sortable_list = [
        Stock.symbol, Stock.current_price, Stock.daily_change, Stock.market_cap
    ]
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    name = "Stock"
    name_plural = "Stocks"
    icon = "fa-solid fa-chart-simple"
    form_excluded_columns = [Stock.holdings, Stock.orders, Stock.price_history]


class StockHoldingAdmin(ModelView, model=StockHolding):
    column_list = [
        StockHolding.id, StockHolding.user_id, StockHolding.stock_id,
        StockHolding.quantity, StockHolding.average_buy_price, StockHolding.total_invested
    ]
    column_sortable_list = [StockHolding.quantity, StockHolding.total_invested]
    can_create = False
    can_edit = False
    can_delete = False
    can_view_details = True
    name = "Stock Holding"
    name_plural = "Stock Holdings"
    icon = "fa-solid fa-briefcase"


class StockOrderAdmin(ModelView, model=StockOrder):
    column_list = [
        StockOrder.id, StockOrder.user_id, StockOrder.stock_id,
        StockOrder.order_type, StockOrder.quantity, StockOrder.price_per_share,
        StockOrder.total_amount, StockOrder.status, StockOrder.created_at
    ]
    column_sortable_list = [
        StockOrder.order_type, StockOrder.quantity, StockOrder.total_amount,
        StockOrder.status, StockOrder.created_at
    ]
    column_default_sort = [(StockOrder.created_at, True)]
    can_create = False
    can_edit = False
    can_delete = False
    can_view_details = True
    name = "Stock Order"
    name_plural = "Stock Orders"
    icon = "fa-solid fa-receipt"


class StockPriceHistoryAdmin(ModelView, model=StockPriceHistory):
    column_list = [
        StockPriceHistory.id, StockPriceHistory.stock_id,
        StockPriceHistory.open_price, StockPriceHistory.close_price,
        StockPriceHistory.high_price, StockPriceHistory.low_price,
        StockPriceHistory.volume, StockPriceHistory.recorded_at
    ]
    column_sortable_list = [StockPriceHistory.recorded_at]
    column_default_sort = [(StockPriceHistory.recorded_at, True)]
    can_create = False
    can_edit = False
    can_delete = False
    can_view_details = True
    name = "Stock Price History"
    name_plural = "Stock Price History"
    icon = "fa-solid fa-clock-rotate-left"


class SystemSettingAdmin(ModelView, model=SystemSetting):
    column_list = [
        SystemSetting.id, SystemSetting.key, SystemSetting.value,
        SystemSetting.description, SystemSetting.updated_at
    ]
    column_searchable_list = [SystemSetting.key]
    column_sortable_list = [SystemSetting.key, SystemSetting.updated_at]
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    name = "System Setting"
    name_plural = "System Settings"
    icon = "fa-solid fa-gear"


def setup_admin(app):
    """Setup SQLAdmin with all model views"""
    admin = Admin(
        app,
        sync_engine,
        authentication_backend=AdminAuth(secret_key=settings.SECRET_KEY),
        title="Investment Admin",
        base_url="/admin"
    )
    
    admin.add_view(UserAdmin)
    admin.add_view(WalletAdmin)
    admin.add_view(InvestmentPlanAdmin)
    admin.add_view(InvestmentAdmin)
    admin.add_view(InvestmentEarningAdmin)
    admin.add_view(CryptoWalletAdmin)
    admin.add_view(DepositAdmin)
    admin.add_view(WithdrawalWalletAdmin)
    admin.add_view(WithdrawalAdmin)
    admin.add_view(TransactionAdmin)
    admin.add_view(StockAdmin)
    admin.add_view(StockHoldingAdmin)
    admin.add_view(StockOrderAdmin)
    admin.add_view(StockPriceHistoryAdmin)
    admin.add_view(SystemSettingAdmin)
    
    return admin
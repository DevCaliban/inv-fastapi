"""
Database seed script to create initial data
Run with: python manage.py seed
"""
import asyncio
from decimal import Decimal

from app.database import AsyncSessionLocal, init_db
from app.models import (
    User, Wallet, InvestmentPlan, CryptoWallet, Stock, UserRole, SystemSetting,
    generate_uuid
)
from app.core.security import get_password_hash
from app.services import UserService


async def seed_database():
    """Seed the database with initial data"""
    await init_db()
    
    async with AsyncSessionLocal() as db:
        # Check if already seeded
        from sqlalchemy import select
        result = await db.execute(select(User).limit(1))
        if result.scalar_one_or_none():
            print("Database already seeded. Skipping...")
            return
        
        print("Seeding database...")
        
        # Create super admin user
        admin_user = User(
            id=generate_uuid(),
            email="admin@investment.com",
            username="admin",
            hashed_password=get_password_hash("admin123"),
            full_name="Super Admin",
            role=UserRole.SUPER_ADMIN,
            is_active=True,
            is_verified=True,
            referral_code=UserService.generate_referral_code()
        )
        db.add(admin_user)
        await db.flush()
        
        # Create admin wallet
        admin_wallet = Wallet(id=generate_uuid(), user_id=admin_user.id)
        db.add(admin_wallet)
        
        # Create investment plans (4 plans)
        plans = [
            InvestmentPlan(
                id=generate_uuid(),
                name="Starter Plan",
                description="Perfect for beginners. Low minimum investment with steady returns.",
                min_amount=Decimal("100"),
                max_amount=Decimal("999"),
                daily_return_rate=Decimal("0.5"),
                duration_days=30,
                total_return_rate=Decimal("15"),
                referral_bonus_rate=Decimal("0.03"),
                is_active=True
            ),
            InvestmentPlan(
                id=generate_uuid(),
                name="Growth Plan",
                description="For investors looking to grow their portfolio steadily.",
                min_amount=Decimal("1000"),
                max_amount=Decimal("9999"),
                daily_return_rate=Decimal("0.8"),
                duration_days=60,
                total_return_rate=Decimal("48"),
                referral_bonus_rate=Decimal("0.05"),
                is_active=True
            ),
            InvestmentPlan(
                id=generate_uuid(),
                name="Premium Plan",
                description="High returns for serious investors with significant capital.",
                min_amount=Decimal("10000"),
                max_amount=Decimal("49999"),
                daily_return_rate=Decimal("1.2"),
                duration_days=90,
                total_return_rate=Decimal("108"),
                referral_bonus_rate=Decimal("0.07"),
                is_active=True
            ),
            InvestmentPlan(
                id=generate_uuid(),
                name="VIP Plan",
                description="Exclusive plan for VIP investors. Maximum returns guaranteed.",
                min_amount=Decimal("50000"),
                max_amount=Decimal("1000000"),
                daily_return_rate=Decimal("1.5"),
                duration_days=120,
                total_return_rate=Decimal("180"),
                referral_bonus_rate=Decimal("0.10"),
                is_active=True
            ),
        ]
        for plan in plans:
            db.add(plan)
        
        # Create crypto wallets
        crypto_wallets = [
            CryptoWallet(
                id=generate_uuid(),
                symbol="BTC",
                network="Bitcoin",
                wallet_address="bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh",
                name="Bitcoin Wallet",
                is_active=True
            ),
            CryptoWallet(
                id=generate_uuid(),
                symbol="ETH",
                network="ERC20",
                wallet_address="0x742d35Cc6634C0532925a3b844Bc9e7595f7A9E2",
                name="Ethereum Wallet",
                is_active=True
            ),
            CryptoWallet(
                id=generate_uuid(),
                symbol="USDT",
                network="TRC20",
                wallet_address="TN8RLDp3cMegVdqGvzSP2nGrC5qH7WVfak",
                name="USDT TRC20 Wallet",
                is_active=True
            ),
            CryptoWallet(
                id=generate_uuid(),
                symbol="USDT",
                network="ERC20",
                wallet_address="0x742d35Cc6634C0532925a3b844Bc9e7595f7A9E2",
                name="USDT ERC20 Wallet",
                is_active=True
            ),
            CryptoWallet(
                id=generate_uuid(),
                symbol="BNB",
                network="BEP20",
                wallet_address="bnb1grpf0955h0ykzq3ar5nmum7y6gdfl6lxfn46h2",
                name="BNB Wallet",
                is_active=True
            ),
        ]
        for wallet in crypto_wallets:
            db.add(wallet)
        
        # Create sample stocks
        stocks = [
            Stock(
                id=generate_uuid(),
                symbol="INVT",
                name="Investment Corp",
                description="Our flagship investment company stock",
                current_price=Decimal("50.00"),
                previous_price=Decimal("48.50"),
                total_shares=1000000,
                available_shares=800000,
                market_cap=Decimal("50000000"),
                daily_change=Decimal("3.09"),
                is_active=True
            ),
            Stock(
                id=generate_uuid(),
                symbol="TECH",
                name="Tech Solutions Inc",
                description="Leading technology solutions provider",
                current_price=Decimal("125.75"),
                previous_price=Decimal("123.00"),
                total_shares=500000,
                available_shares=450000,
                market_cap=Decimal("62875000"),
                daily_change=Decimal("2.24"),
                is_active=True
            ),
            Stock(
                id=generate_uuid(),
                symbol="GRWT",
                name="Growth Industries",
                description="Diversified growth-focused company",
                current_price=Decimal("75.50"),
                previous_price=Decimal("76.25"),
                total_shares=750000,
                available_shares=600000,
                market_cap=Decimal("56625000"),
                daily_change=Decimal("-0.98"),
                is_active=True
            ),
            Stock(
                id=generate_uuid(),
                symbol="ENRG",
                name="Energy Future Ltd",
                description="Renewable energy and sustainability",
                current_price=Decimal("200.00"),
                previous_price=Decimal("195.00"),
                total_shares=250000,
                available_shares=200000,
                market_cap=Decimal("50000000"),
                daily_change=Decimal("2.56"),
                is_active=True
            ),
            Stock(
                id=generate_uuid(),
                symbol="FINC",
                name="Finance Holdings",
                description="Financial services and banking",
                current_price=Decimal("85.25"),
                previous_price=Decimal("84.00"),
                total_shares=600000,
                available_shares=500000,
                market_cap=Decimal("51150000"),
                daily_change=Decimal("1.49"),
                is_active=True
            ),
        ]
        for stock in stocks:
            db.add(stock)
        
        # Create system settings
        system_settings = [
            SystemSetting(
                id=generate_uuid(),
                key="withdrawal_fee_rate",
                value="0.02",
                description="Withdrawal fee rate (2%)"
            ),
            SystemSetting(
                id=generate_uuid(),
                key="min_withdrawal",
                value="10.00",
                description="Minimum withdrawal amount in USD"
            ),
            SystemSetting(
                id=generate_uuid(),
                key="max_withdrawal",
                value="100000.00",
                description="Maximum withdrawal amount in USD"
            ),
            SystemSetting(
                id=generate_uuid(),
                key="referral_levels",
                value="3",
                description="Number of referral levels for bonuses"
            ),
        ]
        for setting in system_settings:
            db.add(setting)
        
        await db.commit()
        print("Database seeded successfully!")
        print("\nDefault Admin Credentials:")
        print("  Username: admin")
        print("  Password: admin123")
        print("  Email: admin@investment.com")


if __name__ == "__main__":
    asyncio.run(seed_database())

# seed_crypto_wallets.py
import asyncio
import uuid
from decimal import Decimal
from app.database import AsyncSessionLocal
from app.models import CryptoWallet
from app.schemas import CryptoWalletCreate

async def seed_crypto_wallets():
    async with AsyncSessionLocal() as db:
        # Check if any crypto wallets exist
        from sqlalchemy import select
        result = await db.execute(select(CryptoWallet))
        existing = result.scalars().all()
        
        if existing:
            print(f"Found {len(existing)} existing crypto wallets:")
            for wallet in existing:
                print(f"  - {wallet.name} ({wallet.symbol}): {wallet.id}, active={wallet.is_active}")
        else:
            print("No crypto wallets found. Creating default wallets...")
        
        # Create some default crypto wallets if none exist
        default_wallets = [
            {
                "name": "Bitcoin",
                "symbol": "BTC",
                "address": "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
                "network": "Bitcoin",
                "qr_code": "https://api.qrserver.com/v1/create-qr-code/?size=200x200&data=1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
                "is_active": True,
                "min_deposit": Decimal("0.0001")
            },
            {
                "name": "Ethereum",
                "symbol": "ETH",
                "address": "0x742d35Cc6634C0532925a3b844Bc9e8F4bA5B6f3",
                "network": "Ethereum ERC20",
                "qr_code": "https://api.qrserver.com/v1/create-qr-code/?size=200x200&data=0x742d35Cc6634C0532925a3b844Bc9e8F4bA5B6f3",
                "is_active": True,
                "min_deposit": Decimal("0.01")
            },
            {
                "name": "Tether (USDT)",
                "symbol": "USDT",
                "address": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
                "network": "Ethereum ERC20",
                "qr_code": "https://api.qrserver.com/v1/create-qr-code/?size=200x200&data=0xdAC17F958D2ee523a2206206994597C13D831ec7",
                "is_active": True,
                "min_deposit": Decimal("10")
            }
        ]
        
        created = 0
        for wallet_data in default_wallets:
            # Check if wallet with this symbol already exists
            result = await db.execute(
                select(CryptoWallet).where(CryptoWallet.symbol == wallet_data["symbol"])
            )
            existing = result.scalar_one_or_none()
            
            if not existing:
                wallet = CryptoWallet(
                    id=str(uuid.uuid4()),
                    **wallet_data
                )
                db.add(wallet)
                created += 1
        
        if created > 0:
            await db.commit()
            print(f"Created {created} new crypto wallets")
        
        # List all wallets
        result = await db.execute(select(CryptoWallet))
        all_wallets = result.scalars().all()
        print(f"\nTotal crypto wallets: {len(all_wallets)}")
        for wallet in all_wallets:
            print(f"  - {wallet.name} ({wallet.symbol}): {wallet.id}, active={wallet.is_active}")

if __name__ == "__main__":
    asyncio.run(seed_crypto_wallets())
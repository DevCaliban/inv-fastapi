import uuid
from decimal import Decimal
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models import Wallet, Transaction, TransactionType, TransactionStatus


class WalletService:
    @staticmethod
    async def get_by_user_id(db: AsyncSession, user_id: str) -> Optional[Wallet]:
        result = await db.execute(
            select(Wallet).where(Wallet.user_id == user_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def credit(
        db: AsyncSession,
        wallet: Wallet,
        amount: Decimal,
        transaction_type: TransactionType,
        reference_id: Optional[str] = None,
        description: Optional[str] = None
    ) -> Transaction:
        """Credit amount to wallet and create transaction record"""
        balance_before = wallet.balance
        wallet.balance += amount
        
        # Update appropriate total based on transaction type
        if transaction_type == TransactionType.DEPOSIT:
            wallet.total_deposited += amount
        elif transaction_type == TransactionType.EARNING:
            wallet.total_earnings += amount
        elif transaction_type == TransactionType.STOCK_SALE:
            pass  # Just balance update
        elif transaction_type == TransactionType.REFERRAL_BONUS:
            wallet.total_earnings += amount
        
        # Create transaction record
        transaction = Transaction(
            user_id=wallet.user_id,
            type=transaction_type,
            amount=amount,
            balance_before=balance_before,
            balance_after=wallet.balance,
            reference_id=reference_id,
            description=description,
            status=TransactionStatus.CONFIRMED
        )
        db.add(transaction)
        await db.commit()
        await db.refresh(wallet)
        await db.refresh(transaction)
        
        return transaction
    
    @staticmethod
    async def debit(
        db: AsyncSession,
        wallet: Wallet,
        amount: Decimal,
        transaction_type: TransactionType,
        reference_id: Optional[str] = None,
        description: Optional[str] = None
    ) -> Transaction:
        """Debit amount from wallet and create transaction record"""
        if wallet.balance < amount:
            raise ValueError("Insufficient balance")
        
        balance_before = wallet.balance
        wallet.balance -= amount
        
        # Update appropriate total based on transaction type
        if transaction_type == TransactionType.WITHDRAWAL:
            wallet.total_withdrawn += amount
        elif transaction_type == TransactionType.INVESTMENT:
            wallet.total_invested += amount
        elif transaction_type == TransactionType.STOCK_PURCHASE:
            pass  # Just balance update
        
        # Create transaction record
        transaction = Transaction(
            user_id=wallet.user_id,
            type=transaction_type,
            amount=amount,
            balance_before=balance_before,
            balance_after=wallet.balance,
            reference_id=reference_id,
            description=description,
            status=TransactionStatus.CONFIRMED
        )
        db.add(transaction)
        await db.commit()
        await db.refresh(wallet)
        await db.refresh(transaction)
        
        return transaction
    
    @staticmethod
    async def reverse_debit(
        db: AsyncSession,
        wallet: Wallet,
        amount: Decimal,
        transaction_type: TransactionType,
        original_type: TransactionType,
        reference_id: Optional[str] = None,
        description: Optional[str] = None
    ) -> Transaction:
        """Reverse a debit (refund)"""
        balance_before = wallet.balance
        wallet.balance += amount
        
        # Reverse appropriate total based on original transaction type
        if original_type == TransactionType.WITHDRAWAL:
            wallet.total_withdrawn -= amount
        elif original_type == TransactionType.INVESTMENT:
            wallet.total_invested -= amount
        
        # Create transaction record
        transaction = Transaction(
            user_id=wallet.user_id,
            type=transaction_type,
            amount=amount,
            balance_before=balance_before,
            balance_after=wallet.balance,
            reference_id=reference_id,
            description=description,
            status=TransactionStatus.CONFIRMED
        )
        db.add(transaction)
        await db.commit()
        await db.refresh(wallet)
        await db.refresh(transaction)
        
        return transaction

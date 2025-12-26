import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import joinedload
import asyncio
import logging

from app.models import (
    Withdrawal, WithdrawalWallet, Wallet, User,
    WithdrawalStatus, TransactionType
)
from app.schemas import WithdrawalCreate, WithdrawalWalletCreate, WithdrawalWalletUpdate
from app.services.wallet_service import WalletService
from app.email import email_service

logger = logging.getLogger(__name__)


class WithdrawalWalletService:
    @staticmethod
    async def get_by_id(
        db: AsyncSession,
        wallet_id: str
    ) -> Optional[WithdrawalWallet]:
        result = await db.execute(
            select(WithdrawalWallet).where(WithdrawalWallet.id == wallet_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_user_wallets(
        db: AsyncSession,
        user_id: str
    ) -> List[WithdrawalWallet]:
        result = await db.execute(
            select(WithdrawalWallet)
            .where(WithdrawalWallet.user_id == user_id)
            .order_by(WithdrawalWallet.is_default.desc(), WithdrawalWallet.created_at.desc())
        )
        return list(result.scalars().all())
    
    @staticmethod
    async def create(
        db: AsyncSession,
        user: User,
        wallet_data: WithdrawalWalletCreate
    ) -> WithdrawalWallet:
        # If setting as default, unset other defaults
        if wallet_data.is_default:
            existing = await db.execute(
                select(WithdrawalWallet)
                .where(
                    and_(
                        WithdrawalWallet.user_id == user.id,
                        WithdrawalWallet.is_default == True
                    )
                )
            )
            for w in existing.scalars().all():
                w.is_default = False
        
        withdrawal_wallet = WithdrawalWallet(
            user_id=user.id,
            **wallet_data.model_dump()
        )
        db.add(withdrawal_wallet)
        await db.commit()
        await db.refresh(withdrawal_wallet)
        return withdrawal_wallet
    
    @staticmethod
    async def update(
        db: AsyncSession,
        user: User,
        withdrawal_wallet: WithdrawalWallet,
        wallet_data: WithdrawalWalletUpdate
    ) -> WithdrawalWallet:
        update_data = wallet_data.model_dump(exclude_unset=True)
        
        # If setting as default, unset other defaults
        if update_data.get("is_default"):
            existing = await db.execute(
                select(WithdrawalWallet)
                .where(
                    and_(
                        WithdrawalWallet.user_id == user.id,
                        WithdrawalWallet.is_default == True,
                        WithdrawalWallet.id != withdrawal_wallet.id
                    )
                )
            )
            for w in existing.scalars().all():
                w.is_default = False
        
        for field, value in update_data.items():
            setattr(withdrawal_wallet, field, value)
        
        await db.commit()
        await db.refresh(withdrawal_wallet)
        return withdrawal_wallet
    
    @staticmethod
    async def delete(db: AsyncSession, withdrawal_wallet: WithdrawalWallet) -> bool:
        # Check if wallet has pending withdrawals
        result = await db.execute(
            select(func.count(Withdrawal.id))
            .where(
                and_(
                    Withdrawal.withdrawal_wallet_id == withdrawal_wallet.id,
                    Withdrawal.status.in_([
                        WithdrawalStatus.PENDING,
                        WithdrawalStatus.PROCESSING
                    ])
                )
            )
        )
        pending_count = result.scalar() or 0
        if pending_count > 0:
            raise ValueError("Cannot delete wallet with pending withdrawals")
        
        await db.delete(withdrawal_wallet)
        await db.commit()
        return True


class WithdrawalService:
    # Default withdrawal fee percentage
    WITHDRAWAL_FEE_RATE = Decimal("0.02")  # 2%
    MIN_WITHDRAWAL = Decimal("10.00")
    
    @staticmethod
    async def get_by_id(db: AsyncSession, withdrawal_id: str) -> Optional[Withdrawal]:
        result = await db.execute(
            select(Withdrawal)
            .options(joinedload(Withdrawal.withdrawal_wallet))
            .where(Withdrawal.id == withdrawal_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_user_withdrawals(
        db: AsyncSession,
        user_id: str,
        status: Optional[WithdrawalStatus] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[Withdrawal]:
        query = (
            select(Withdrawal)
            .options(joinedload(Withdrawal.withdrawal_wallet))
            .where(Withdrawal.user_id == user_id)
        )
        if status:
            query = query.where(Withdrawal.status == status)
        query = query.offset(skip).limit(limit).order_by(Withdrawal.created_at.desc())
        result = await db.execute(query)
        return list(result.unique().scalars().all())
    
    @staticmethod
    async def get_pending_withdrawals(db: AsyncSession) -> List[Withdrawal]:
        result = await db.execute(
            select(Withdrawal)
            .options(joinedload(Withdrawal.withdrawal_wallet))
            .where(Withdrawal.status == WithdrawalStatus.PENDING)
            .order_by(Withdrawal.created_at.asc())
        )
        return list(result.unique().scalars().all())
    
    @staticmethod
    async def create(
        db: AsyncSession,
        user: User,
        withdrawal_data: WithdrawalCreate
    ) -> Withdrawal:
        # Verify withdrawal wallet exists and belongs to user
        withdrawal_wallet = await WithdrawalWalletService.get_by_id(
            db, withdrawal_data.withdrawal_wallet_id
        )
        if not withdrawal_wallet or withdrawal_wallet.user_id != user.id:
            raise ValueError("Invalid withdrawal wallet")
        
        # Validate minimum withdrawal
        if withdrawal_data.amount < WithdrawalService.MIN_WITHDRAWAL:
            raise ValueError(f"Minimum withdrawal is {WithdrawalService.MIN_WITHDRAWAL}")
        
        # Get user wallet
        wallet = await db.execute(
            select(Wallet).where(Wallet.user_id == user.id)
        )
        wallet = wallet.scalar_one_or_none()
        if not wallet:
            raise ValueError("User wallet not found")
        
        # Calculate fee and net amount
        fee = withdrawal_data.amount * WithdrawalService.WITHDRAWAL_FEE_RATE
        net_amount = withdrawal_data.amount - fee
        
        # Check balance
        if wallet.balance < withdrawal_data.amount:
            raise ValueError("Insufficient balance")
        
        # Debit wallet (hold funds)
        await WalletService.debit(
            db, wallet, withdrawal_data.amount,
            TransactionType.WITHDRAWAL,
            description=f"Withdrawal request (pending)"
        )
        
        # Create withdrawal
        withdrawal = Withdrawal(
            user_id=user.id,
            withdrawal_wallet_id=withdrawal_data.withdrawal_wallet_id,
            amount=withdrawal_data.amount,
            fee=fee,
            net_amount=net_amount
        )
        db.add(withdrawal)
        await db.commit()
        await db.refresh(withdrawal)
        
        # Re-fetch with relationships
        result = await WithdrawalService.get_by_id(db, withdrawal.id)
        
        # Send withdrawal initiated email (non-blocking)
        asyncio.create_task(
            WithdrawalService._send_withdrawal_initiated_email(user, result, withdrawal_wallet)
        )
        
        return result
    
    @staticmethod
    async def _send_withdrawal_initiated_email(
        user: User, 
        withdrawal: Withdrawal, 
        withdrawal_wallet: WithdrawalWallet
    ):
        """Send withdrawal initiated email."""
        try:
            await email_service.send_withdrawal_initiated_email(
                to_email=user.email,
                username=user.username,
                withdrawal_id=withdrawal.id,
                amount=str(withdrawal.amount),
                fee=str(withdrawal.fee),
                net_amount=str(withdrawal.net_amount),
                symbol=withdrawal_wallet.symbol,
                network=withdrawal_wallet.network,
                wallet_address=withdrawal_wallet.wallet_address,
                created_at=withdrawal.created_at
            )
        except Exception as e:
            logger.error(f"Failed to send withdrawal initiated email: {e}")
    
    @staticmethod
    async def process(
        db: AsyncSession,
        withdrawal: Withdrawal,
        tx_hash: Optional[str] = None,
        admin_note: Optional[str] = None
    ) -> Withdrawal:
        if withdrawal.status not in [WithdrawalStatus.PENDING, WithdrawalStatus.PROCESSING]:
            raise ValueError("Withdrawal cannot be processed")
        
        withdrawal.status = WithdrawalStatus.PROCESSING
        await db.commit()
        await db.refresh(withdrawal)
        return withdrawal
    
    @staticmethod
    async def complete(
        db: AsyncSession,
        withdrawal: Withdrawal,
        tx_hash: Optional[str] = None,
        admin_note: Optional[str] = None
    ) -> Withdrawal:
        if withdrawal.status not in [WithdrawalStatus.PENDING, WithdrawalStatus.PROCESSING]:
            raise ValueError("Withdrawal cannot be completed")
        
        # Get user wallet to update total_withdrawn
        wallet = await db.execute(
            select(Wallet).where(Wallet.user_id == withdrawal.user_id)
        )
        wallet = wallet.scalar_one_or_none()
        if wallet:
            wallet.total_withdrawn += withdrawal.amount
        
        # Get user for email
        user_result = await db.execute(
            select(User).where(User.id == withdrawal.user_id)
        )
        user = user_result.scalar_one_or_none()
        
        withdrawal.status = WithdrawalStatus.COMPLETED
        withdrawal.tx_hash = tx_hash
        withdrawal.admin_note = admin_note
        withdrawal.processed_at = datetime.utcnow()
        
        await db.commit()
        await db.refresh(withdrawal)
        if wallet:
            await db.refresh(wallet)
        
        # Re-fetch with relationships
        result = await WithdrawalService.get_by_id(db, withdrawal.id)
        
        # Send withdrawal completed email (non-blocking)
        if user and result:
            asyncio.create_task(
                WithdrawalService._send_withdrawal_completed_email(user, result, wallet)
            )
        
        return result
    
    @staticmethod
    async def _send_withdrawal_completed_email(
        user: User, 
        withdrawal: Withdrawal, 
        wallet: Optional[Wallet]
    ):
        """Send withdrawal completed email."""
        try:
            await email_service.send_withdrawal_completed_email(
                to_email=user.email,
                username=user.username,
                withdrawal_id=withdrawal.id,
                amount=str(withdrawal.amount),
                fee=str(withdrawal.fee),
                net_amount=str(withdrawal.net_amount),
                symbol=withdrawal.withdrawal_wallet.symbol if withdrawal.withdrawal_wallet else "CRYPTO",
                network=withdrawal.withdrawal_wallet.network if withdrawal.withdrawal_wallet else "Unknown",
                wallet_address=withdrawal.withdrawal_wallet.wallet_address if withdrawal.withdrawal_wallet else "",
                tx_hash=withdrawal.tx_hash,
                remaining_balance=str(wallet.balance) if wallet else "0.00",
                total_withdrawn=str(wallet.total_withdrawn) if wallet else "0.00",
                processed_at=withdrawal.processed_at or datetime.utcnow()
            )
        except Exception as e:
            logger.error(f"Failed to send withdrawal completed email: {e}")
    
    @staticmethod
    async def reject(
        db: AsyncSession,
        withdrawal: Withdrawal,
        admin_note: Optional[str] = None
    ) -> Withdrawal:
        if withdrawal.status not in [WithdrawalStatus.PENDING, WithdrawalStatus.PROCESSING]:
            raise ValueError("Withdrawal cannot be rejected")
        
        # Get user for email
        user_result = await db.execute(
            select(User).where(User.id == withdrawal.user_id)
        )
        user = user_result.scalar_one_or_none()
        
        # Refund to wallet
        wallet = await db.execute(
            select(Wallet).where(Wallet.user_id == withdrawal.user_id)
        )
        wallet = wallet.scalar_one_or_none()
        if wallet:
            await WalletService.reverse_debit(
                db, wallet, withdrawal.amount,
                TransactionType.DEPOSIT,
                TransactionType.WITHDRAWAL,
                reference_id=withdrawal.id,
                description="Withdrawal rejected - refunded"
            )
        
        withdrawal.status = WithdrawalStatus.REJECTED
        withdrawal.admin_note = admin_note
        
        await db.commit()
        await db.refresh(withdrawal)
        if wallet:
            await db.refresh(wallet)
        
        # Re-fetch with relationships
        result = await WithdrawalService.get_by_id(db, withdrawal.id)
        
        # Send withdrawal rejected email (non-blocking)
        if user and result:
            asyncio.create_task(
                WithdrawalService._send_withdrawal_rejected_email(user, result, wallet, admin_note)
            )
        
        return result
    
    @staticmethod
    async def _send_withdrawal_rejected_email(
        user: User, 
        withdrawal: Withdrawal, 
        wallet: Optional[Wallet],
        admin_note: Optional[str]
    ):
        """Send withdrawal rejected email."""
        try:
            await email_service.send_withdrawal_rejected_email(
                to_email=user.email,
                username=user.username,
                withdrawal_id=withdrawal.id,
                amount=str(withdrawal.amount),
                symbol=withdrawal.withdrawal_wallet.symbol if withdrawal.withdrawal_wallet else "CRYPTO",
                network=withdrawal.withdrawal_wallet.network if withdrawal.withdrawal_wallet else "Unknown",
                new_balance=str(wallet.balance) if wallet else "0.00",
                admin_note=admin_note
            )
        except Exception as e:
            logger.error(f"Failed to send withdrawal rejected email: {e}")
    
    @staticmethod
    async def count_pending(db: AsyncSession) -> int:
        result = await db.execute(
            select(func.count(Withdrawal.id))
            .where(Withdrawal.status == WithdrawalStatus.PENDING)
        )
        return result.scalar() or 0
    
    @staticmethod
    async def sum_completed(db: AsyncSession) -> Decimal:
        result = await db.execute(
            select(func.sum(Withdrawal.amount))
            .where(Withdrawal.status == WithdrawalStatus.COMPLETED)
        )
        return result.scalar() or Decimal("0")

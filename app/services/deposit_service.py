import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload, joinedload
import asyncio
import logging

from app.models import (
    Deposit, CryptoWallet, Wallet, User,
    TransactionStatus, TransactionType
)
from app.schemas import DepositCreate, CryptoWalletCreate, CryptoWalletUpdate
from app.services.wallet_service import WalletService
from app.email import email_service

logger = logging.getLogger(__name__)


class CryptoWalletService:
    @staticmethod
    async def get_by_id(db: AsyncSession, wallet_id: str) -> Optional[CryptoWallet]:
        result = await db.execute(
            select(CryptoWallet).where(CryptoWallet.id == wallet_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_by_id_with_relations(db: AsyncSession, wallet_id: str) -> Optional[CryptoWallet]:
        result = await db.execute(
            select(CryptoWallet).where(CryptoWallet.id == wallet_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_all_active(db: AsyncSession) -> List[CryptoWallet]:
        result = await db.execute(
            select(CryptoWallet)
            .where(CryptoWallet.is_active == True)
            .order_by(CryptoWallet.symbol)
        )
        return list(result.scalars().all())
    
    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[CryptoWallet]:
        result = await db.execute(
            select(CryptoWallet)
            .offset(skip)
            .limit(limit)
            .order_by(CryptoWallet.created_at.desc())
        )
        return list(result.scalars().all())
    
    @staticmethod
    async def create(db: AsyncSession, wallet_data: CryptoWalletCreate) -> CryptoWallet:
        crypto_wallet = CryptoWallet(**wallet_data.model_dump())
        db.add(crypto_wallet)
        await db.commit()
        await db.refresh(crypto_wallet)
        return crypto_wallet
    
    @staticmethod
    async def update(
        db: AsyncSession,
        crypto_wallet: CryptoWallet,
        wallet_data: CryptoWalletUpdate
    ) -> CryptoWallet:
        update_data = wallet_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(crypto_wallet, field, value)
        await db.commit()
        await db.refresh(crypto_wallet)
        return crypto_wallet
    
    @staticmethod
    async def delete(db: AsyncSession, crypto_wallet: CryptoWallet) -> bool:
        await db.delete(crypto_wallet)
        await db.commit()
        return True


class DepositService:
    @staticmethod
    async def get_by_id(db: AsyncSession, deposit_id: str) -> Optional[Deposit]:
        # Eager load the relationship
        result = await db.execute(
            select(Deposit)
            .options(joinedload(Deposit.crypto_wallet))
            .where(Deposit.id == deposit_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_by_id_with_relations(db: AsyncSession, deposit_id: str) -> Optional[Deposit]:
        # Eager load all necessary relationships
        result = await db.execute(
            select(Deposit)
            .options(
                joinedload(Deposit.crypto_wallet),
                joinedload(Deposit.user)
            )
            .where(Deposit.id == deposit_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_user_deposits(
        db: AsyncSession,
        user_id: str,
        status: Optional[TransactionStatus] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[Deposit]:
        query = (
            select(Deposit)
            .options(joinedload(Deposit.crypto_wallet))
            .where(Deposit.user_id == user_id)
        )
        
        if status:
            query = query.where(Deposit.status == status)
            
        query = query.offset(skip).limit(limit).order_by(Deposit.created_at.desc())
        result = await db.execute(query)
        
        return list(result.unique().scalars().all())
    
    @staticmethod
    async def get_all_deposits(
        db: AsyncSession,
        status: Optional[TransactionStatus] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[Deposit]:
        query = select(Deposit).options(
            joinedload(Deposit.crypto_wallet),
            joinedload(Deposit.user)
        )
        
        if status:
            query = query.where(Deposit.status == status)
            
        query = query.offset(skip).limit(limit).order_by(Deposit.created_at.desc())
        result = await db.execute(query)
        return list(result.unique().scalars().all())
    
    @staticmethod
    async def get_pending_deposits(db: AsyncSession) -> List[Deposit]:
        result = await db.execute(
            select(Deposit)
            .options(joinedload(Deposit.crypto_wallet), joinedload(Deposit.user))
            .where(Deposit.status == TransactionStatus.PENDING)
            .order_by(Deposit.created_at.asc())
        )
        return list(result.unique().scalars().all())
    
    @staticmethod
    async def create(
        db: AsyncSession,
        user: User,
        deposit_data: DepositCreate
    ) -> Deposit:
        # Verify crypto wallet exists and is active
        crypto_wallet = await CryptoWalletService.get_by_id(db, deposit_data.crypto_wallet_id)
        if not crypto_wallet or not crypto_wallet.is_active:
            raise ValueError("Invalid or inactive crypto wallet")
        
        deposit = Deposit(
            user_id=user.id,
            crypto_wallet_id=deposit_data.crypto_wallet_id,
            amount=deposit_data.amount,
            amount_usd=deposit_data.amount_usd,
            tx_hash=deposit_data.tx_hash
        )
        db.add(deposit)
        await db.commit()
        await db.refresh(deposit)
        
        # Re-fetch with relationships before returning
        result = await DepositService.get_by_id(db, deposit.id)
        
        # Send deposit initiated email (non-blocking)
        asyncio.create_task(
            DepositService._send_deposit_initiated_email(user, result, crypto_wallet)
        )
        
        return result
    
    @staticmethod
    async def _send_deposit_initiated_email(user: User, deposit: Deposit, crypto_wallet: CryptoWallet):
        """Send deposit initiated email."""
        try:
            await email_service.send_deposit_initiated_email(
                to_email=user.email,
                username=user.username,
                deposit_id=deposit.id,
                amount=str(deposit.amount),
                amount_usd=str(deposit.amount_usd),
                symbol=crypto_wallet.symbol,
                network=crypto_wallet.network,
                tx_hash=deposit.tx_hash,
                created_at=deposit.created_at
            )
        except Exception as e:
            logger.error(f"Failed to send deposit initiated email: {e}")
    
    @staticmethod
    async def create_and_load(
        db: AsyncSession,
        user: User,
        deposit_data: DepositCreate
    ) -> Deposit:
        # Create the deposit
        deposit = Deposit(
            user_id=user.id,
            crypto_wallet_id=deposit_data.crypto_wallet_id,
            amount=deposit_data.amount,
            amount_usd=deposit_data.amount_usd,
            tx_hash=deposit_data.tx_hash
        )
        db.add(deposit)
        await db.commit()
        
        # Fetch with relationships
        result = await db.execute(
            select(Deposit)
            .options(joinedload(Deposit.crypto_wallet))
            .where(Deposit.id == deposit.id)
        )
        return result.scalar_one()
    
    @staticmethod
    async def confirm(
        db: AsyncSession,
        deposit: Deposit,
        admin_note: Optional[str] = None
    ) -> Deposit:
        if deposit.status != TransactionStatus.PENDING:
            raise ValueError("Deposit is not pending")
        
        # Get user wallet
        wallet = await db.execute(
            select(Wallet).where(Wallet.user_id == deposit.user_id)
        )
        wallet = wallet.scalar_one_or_none()
        if not wallet:
            raise ValueError("User wallet not found")
        
        # Get user for email
        user_result = await db.execute(
            select(User).where(User.id == deposit.user_id)
        )
        user = user_result.scalar_one_or_none()
        
        # Credit wallet
        await WalletService.credit(
            db, wallet, deposit.amount_usd,
            TransactionType.DEPOSIT,
            reference_id=deposit.id,
            description=f"Deposit confirmed"
        )
        
        deposit.status = TransactionStatus.CONFIRMED
        deposit.confirmed_at = datetime.utcnow()
        deposit.admin_note = admin_note
        
        await db.commit()
        await db.refresh(deposit)
        await db.refresh(wallet)
        
        # Fetch with relationships before returning
        result = await db.execute(
            select(Deposit)
            .options(joinedload(Deposit.crypto_wallet))
            .where(Deposit.id == deposit.id)
        )
        confirmed_deposit = result.scalar_one()
        
        # Send deposit confirmed email (non-blocking)
        if user:
            asyncio.create_task(
                DepositService._send_deposit_confirmed_email(
                    user, confirmed_deposit, wallet
                )
            )
        
        return confirmed_deposit
    
    @staticmethod
    async def _send_deposit_confirmed_email(user: User, deposit: Deposit, wallet: Wallet):
        """Send deposit confirmed email."""
        try:
            await email_service.send_deposit_confirmed_email(
                to_email=user.email,
                username=user.username,
                deposit_id=deposit.id,
                amount=str(deposit.amount),
                amount_usd=str(deposit.amount_usd),
                symbol=deposit.crypto_wallet.symbol if deposit.crypto_wallet else "CRYPTO",
                network=deposit.crypto_wallet.network if deposit.crypto_wallet else "Unknown",
                new_balance=str(wallet.balance),
                total_deposited=str(wallet.total_deposited),
                confirmed_at=deposit.confirmed_at or datetime.utcnow()
            )
        except Exception as e:
            logger.error(f"Failed to send deposit confirmed email: {e}")
    
    @staticmethod
    async def reject(
        db: AsyncSession,
        deposit: Deposit,
        admin_note: Optional[str] = None
    ) -> Deposit:
        if deposit.status != TransactionStatus.PENDING:
            raise ValueError("Deposit is not pending")
        
        # Get user for email
        user_result = await db.execute(
            select(User).where(User.id == deposit.user_id)
        )
        user = user_result.scalar_one_or_none()
        
        deposit.status = TransactionStatus.REJECTED
        deposit.admin_note = admin_note
        
        await db.commit()
        await db.refresh(deposit)
        
        # Fetch with relationships before returning
        result = await db.execute(
            select(Deposit)
            .options(joinedload(Deposit.crypto_wallet))
            .where(Deposit.id == deposit.id)
        )
        rejected_deposit = result.scalar_one()
        
        # Send deposit rejected email (non-blocking)
        if user:
            asyncio.create_task(
                DepositService._send_deposit_rejected_email(user, rejected_deposit, admin_note)
            )
        
        return rejected_deposit
    
    @staticmethod
    async def _send_deposit_rejected_email(user: User, deposit: Deposit, admin_note: Optional[str]):
        """Send deposit rejected email."""
        try:
            await email_service.send_deposit_rejected_email(
                to_email=user.email,
                username=user.username,
                deposit_id=deposit.id,
                amount=str(deposit.amount),
                amount_usd=str(deposit.amount_usd),
                symbol=deposit.crypto_wallet.symbol if deposit.crypto_wallet else "CRYPTO",
                network=deposit.crypto_wallet.network if deposit.crypto_wallet else "Unknown",
                admin_note=admin_note
            )
        except Exception as e:
            logger.error(f"Failed to send deposit rejected email: {e}")
    
    @staticmethod
    async def count_pending(db: AsyncSession) -> int:
        result = await db.execute(
            select(func.count(Deposit.id))
            .where(Deposit.status == TransactionStatus.PENDING)
        )
        return result.scalar() or 0
    
    @staticmethod
    async def sum_confirmed(db: AsyncSession) -> Decimal:
        result = await db.execute(
            select(func.sum(Deposit.amount_usd))
            .where(Deposit.status == TransactionStatus.CONFIRMED)
        )
        return result.scalar() or Decimal("0")
    
    @staticmethod
    async def convert_to_response(deposit: Deposit) -> dict:
        """Convert deposit model to response dictionary"""
        return {
            "id": deposit.id,
            "user_id": deposit.user_id,
            "crypto_wallet_id": deposit.crypto_wallet_id,
            "amount": deposit.amount,
            "amount_usd": deposit.amount_usd,
            "tx_hash": deposit.tx_hash,
            "status": deposit.status,
            "confirmed_at": deposit.confirmed_at,
            "admin_note": deposit.admin_note,
            "created_at": deposit.created_at,
            "crypto_wallet": {
                "id": deposit.crypto_wallet.id,
                "symbol": deposit.crypto_wallet.symbol,
                "network": deposit.crypto_wallet.network,
                "wallet_address": deposit.crypto_wallet.wallet_address,
                "name": deposit.crypto_wallet.name,
                "is_active": deposit.crypto_wallet.is_active,
                "created_at": deposit.crypto_wallet.created_at
            } if deposit.crypto_wallet else None
        }

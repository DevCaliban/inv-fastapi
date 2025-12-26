import uuid
from typing import Optional, List
from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.models import Transaction, TransactionType, TransactionStatus


class TransactionService:
    @staticmethod
    async def get_by_id(db: AsyncSession, transaction_id: str) -> Optional[Transaction]:
        result = await db.execute(
            select(Transaction).where(Transaction.id == transaction_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_user_transactions(
        db: AsyncSession,
        user_id: str,
        transaction_type: Optional[TransactionType] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[Transaction]:
        query = select(Transaction).where(Transaction.user_id == user_id)
        if transaction_type:
            query = query.where(Transaction.type == transaction_type)
        query = query.offset(skip).limit(limit).order_by(Transaction.created_at.desc())
        result = await db.execute(query)
        return list(result.scalars().all())
    
    @staticmethod
    async def get_recent_transactions(
        db: AsyncSession,
        user_id: str,
        limit: int = 10
    ) -> List[Transaction]:
        result = await db.execute(
            select(Transaction)
            .where(Transaction.user_id == user_id)
            .order_by(Transaction.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
    
    @staticmethod
    async def sum_by_type(
        db: AsyncSession,
        user_id: str,
        transaction_type: TransactionType
    ) -> Decimal:
        result = await db.execute(
            select(func.sum(Transaction.amount))
            .where(
                Transaction.user_id == user_id,
                Transaction.type == transaction_type,
                Transaction.status == TransactionStatus.CONFIRMED
            )
        )
        return result.scalar() or Decimal("0")

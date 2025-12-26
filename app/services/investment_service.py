import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload
import asyncio
import logging

from app.models import (
    Investment, InvestmentPlan, InvestmentEarning, InvestmentStatus,
    User, Wallet, TransactionType
)
from app.schemas import InvestmentCreate, InvestmentPlanCreate, InvestmentPlanUpdate
from app.services.wallet_service import WalletService
from app.email import email_service

logger = logging.getLogger(__name__)


class InvestmentPlanService:
    @staticmethod
    async def get_by_id(db: AsyncSession, plan_id: str) -> Optional[InvestmentPlan]:
        result = await db.execute(
            select(InvestmentPlan).where(InvestmentPlan.id == plan_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_all_active(db: AsyncSession) -> List[InvestmentPlan]:
        result = await db.execute(
            select(InvestmentPlan)
            .where(InvestmentPlan.is_active == True)
            .order_by(InvestmentPlan.min_amount)
        )
        return list(result.scalars().all())
    
    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[InvestmentPlan]:
        result = await db.execute(
            select(InvestmentPlan)
            .offset(skip)
            .limit(limit)
            .order_by(InvestmentPlan.created_at.desc())
        )
        return list(result.scalars().all())
    
    @staticmethod
    async def create(db: AsyncSession, plan_data: InvestmentPlanCreate) -> InvestmentPlan:
        plan = InvestmentPlan(**plan_data.model_dump())
        db.add(plan)
        await db.commit()
        await db.refresh(plan)
        return plan
    
    @staticmethod
    async def update(
        db: AsyncSession,
        plan: InvestmentPlan,
        plan_data: InvestmentPlanUpdate
    ) -> InvestmentPlan:
        update_data = plan_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(plan, field, value)
        await db.commit()
        await db.refresh(plan)
        return plan
    
    @staticmethod
    async def delete(db: AsyncSession, plan: InvestmentPlan) -> bool:
        # Check if plan has active investments
        result = await db.execute(
            select(func.count(Investment.id))
            .where(
                and_(
                    Investment.plan_id == plan.id,
                    Investment.status == InvestmentStatus.ACTIVE
                )
            )
        )
        active_count = result.scalar() or 0
        if active_count > 0:
            raise ValueError("Cannot delete plan with active investments")
        
        await db.delete(plan)
        await db.commit()
        return True


class InvestmentService:
    @staticmethod
    async def get_by_id(db: AsyncSession, investment_id: str) -> Optional[Investment]:
        result = await db.execute(
            select(Investment)
            .options(selectinload(Investment.plan))
            .where(Investment.id == investment_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_user_investments(
        db: AsyncSession,
        user_id: str,
        status: Optional[InvestmentStatus] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[Investment]:
        query = (
            select(Investment)
            .options(selectinload(Investment.plan))
            .where(Investment.user_id == user_id)
        )
        if status:
            query = query.where(Investment.status == status)
        query = query.offset(skip).limit(limit).order_by(Investment.created_at.desc())
        result = await db.execute(query)
        return list(result.scalars().all())
    
    @staticmethod
    async def get_active_investments(db: AsyncSession) -> List[Investment]:
        """Get all active investments for earnings calculation"""
        result = await db.execute(
            select(Investment)
            .options(selectinload(Investment.plan))
            .where(Investment.status == InvestmentStatus.ACTIVE)
        )
        return list(result.scalars().all())
    
    @staticmethod
    async def create(
        db: AsyncSession,
        user: User,
        investment_data: InvestmentCreate
    ) -> Investment:
        # Get plan
        plan = await InvestmentPlanService.get_by_id(db, investment_data.plan_id)
        if not plan or not plan.is_active:
            raise ValueError("Invalid or inactive investment plan")
        
        # Validate amount
        if investment_data.amount < plan.min_amount:
            raise ValueError(f"Minimum investment amount is {plan.min_amount}")
        if investment_data.amount > plan.max_amount:
            raise ValueError(f"Maximum investment amount is {plan.max_amount}")
        
        # Get wallet
        wallet = await db.execute(
            select(Wallet).where(Wallet.user_id == user.id)
        )
        wallet = wallet.scalar_one_or_none()
        if not wallet or wallet.balance < investment_data.amount:
            raise ValueError("Insufficient balance")
        
        # Calculate expected return and daily earning
        expected_return = investment_data.amount * (1 + plan.total_return_rate / 100)
        daily_earning = investment_data.amount * plan.daily_return_rate / 100
        end_date = datetime.utcnow() + timedelta(days=plan.duration_days)
        
        # Debit wallet
        await WalletService.debit(
            db, wallet, investment_data.amount,
            TransactionType.INVESTMENT,
            description=f"Investment in {plan.name}"
        )
        
        # Create investment
        investment = Investment(
            user_id=user.id,
            plan_id=plan.id,
            amount=investment_data.amount,
            expected_return=expected_return,
            daily_earning=daily_earning,
            end_date=end_date
        )
        db.add(investment)
        
        # Process referral bonus if applicable
        referrer = None
        if user.referred_by_id:
            # Get referrer user
            referrer_result = await db.execute(
                select(User).where(User.id == user.referred_by_id)
            )
            referrer = referrer_result.scalar_one_or_none()
            
            referrer_wallet = await db.execute(
                select(Wallet).where(Wallet.user_id == user.referred_by_id)
            )
            referrer_wallet = referrer_wallet.scalar_one_or_none()
            if referrer_wallet:
                bonus = investment_data.amount * plan.referral_bonus_rate
                await WalletService.credit(
                    db, referrer_wallet, bonus,
                    TransactionType.REFERRAL_BONUS,
                    reference_id=investment.id,
                    description=f"Referral bonus from {user.username}'s investment"
                )
                
                # Send referral bonus email to referrer
                if referrer:
                    await db.refresh(referrer_wallet)
                    asyncio.create_task(
                        InvestmentService._send_referral_bonus_email(
                            referrer, user, investment_data.amount, 
                            plan.referral_bonus_rate, bonus, referrer_wallet
                        )
                    )
        
        await db.commit()
        
        # Re-fetch with plan relationship loaded
        result = await InvestmentService.get_by_id(db, investment.id)
        
        # Send investment started email (non-blocking)
        if result:
            asyncio.create_task(
                InvestmentService._send_investment_started_email(user, result, plan)
            )
        
        return result
    
    @staticmethod
    async def _send_investment_started_email(user: User, investment: Investment, plan: InvestmentPlan):
        """Send investment started email."""
        try:
            await email_service.send_investment_started_email(
                to_email=user.email,
                username=user.username,
                investment_id=investment.id,
                plan_name=plan.name,
                amount=str(investment.amount),
                daily_rate=str(plan.daily_return_rate),
                daily_earning=str(investment.daily_earning),
                duration_days=plan.duration_days,
                total_return_rate=str(plan.total_return_rate),
                expected_return=str(investment.expected_return),
                start_date=investment.created_at,
                end_date=investment.end_date
            )
        except Exception as e:
            logger.error(f"Failed to send investment started email: {e}")
    
    @staticmethod
    async def _send_referral_bonus_email(
        referrer: User, 
        referred: User, 
        investment_amount: Decimal,
        bonus_rate: Decimal,
        bonus_amount: Decimal,
        wallet: Wallet
    ):
        """Send referral bonus email."""
        try:
            await email_service.send_referral_bonus_email(
                to_email=referrer.email,
                username=referrer.username,
                referral_code=referrer.referral_code,
                referred_username=referred.username,
                investment_amount=str(investment_amount),
                bonus_rate=str(bonus_rate * 100),  # Convert to percentage
                bonus_amount=str(bonus_amount),
                new_balance=str(wallet.balance),
                total_bonus_earned=str(wallet.total_bonus),
                total_referrals=1,  # Would be calculated properly in production
                credited_at=datetime.utcnow()
            )
        except Exception as e:
            logger.error(f"Failed to send referral bonus email: {e}")
    
    @staticmethod
    async def calculate_and_credit_earnings(db: AsyncSession) -> int:
        """Calculate and credit earnings for all active investments"""
        investments = await InvestmentService.get_active_investments(db)
        processed_count = 0
        now = datetime.utcnow()
        
        for investment in investments:
            # Check if investment has ended
            if now >= investment.end_date:
                investment.status = InvestmentStatus.COMPLETED
                # Credit remaining earnings plus principal
                remaining = investment.expected_return - investment.current_earnings
                if remaining > 0:
                    wallet = await db.execute(
                        select(Wallet).where(Wallet.user_id == investment.user_id)
                    )
                    wallet = wallet.scalar_one_or_none()
                    if wallet:
                        await WalletService.credit(
                            db, wallet, remaining + investment.amount,
                            TransactionType.EARNING,
                            reference_id=investment.id,
                            description=f"Investment matured: {investment.plan.name}"
                        )
                        
                        # Create earning record
                        earning = InvestmentEarning(
                            investment_id=investment.id,
                            amount=remaining,
                            earning_date=now
                        )
                        db.add(earning)
                        investment.current_earnings = investment.expected_return - investment.amount
                        investment.last_earning_date = now
                processed_count += 1
                continue
            
            # Check if we should credit daily earnings
            should_credit = False
            if investment.last_earning_date is None:
                # First earning - check if at least 24 hours since start
                if (now - investment.start_date).total_seconds() >= 86400:
                    should_credit = True
            else:
                # Check if 24 hours since last earning
                if (now - investment.last_earning_date).total_seconds() >= 86400:
                    should_credit = True
            
            if should_credit:
                wallet = await db.execute(
                    select(Wallet).where(Wallet.user_id == investment.user_id)
                )
                wallet = wallet.scalar_one_or_none()
                if wallet:
                    # Calculate days of earnings to credit
                    if investment.last_earning_date:
                        days = int((now - investment.last_earning_date).total_seconds() / 86400)
                    else:
                        days = int((now - investment.start_date).total_seconds() / 86400)
                    
                    earning_amount = investment.daily_earning * days
                    
                    # Don't exceed expected return
                    max_remaining = investment.expected_return - investment.amount - investment.current_earnings
                    earning_amount = min(earning_amount, max_remaining)
                    
                    if earning_amount > 0:
                        await WalletService.credit(
                            db, wallet, earning_amount,
                            TransactionType.EARNING,
                            reference_id=investment.id,
                            description=f"Daily earning from {investment.plan.name}"
                        )
                        
                        # Create earning record
                        earning = InvestmentEarning(
                            investment_id=investment.id,
                            amount=earning_amount,
                            earning_date=now
                        )
                        db.add(earning)
                        
                        investment.current_earnings += earning_amount
                        investment.last_earning_date = now
                        processed_count += 1
        
        await db.commit()
        return processed_count
    
    @staticmethod
    async def get_investment_earnings(
        db: AsyncSession,
        investment_id: str
    ) -> List[InvestmentEarning]:
        result = await db.execute(
            select(InvestmentEarning)
            .where(InvestmentEarning.investment_id == investment_id)
            .order_by(InvestmentEarning.earning_date.desc())
        )
        return list(result.scalars().all())
    
    @staticmethod
    async def count_active_investments(db: AsyncSession, user_id: Optional[str] = None) -> int:
        query = select(func.count(Investment.id)).where(
            Investment.status == InvestmentStatus.ACTIVE
        )
        if user_id:
            query = query.where(Investment.user_id == user_id)
        result = await db.execute(query)
        return result.scalar() or 0
    
    @staticmethod
    async def sum_active_investments(db: AsyncSession, user_id: Optional[str] = None) -> Decimal:
        query = select(func.sum(Investment.amount)).where(
            Investment.status == InvestmentStatus.ACTIVE
        )
        if user_id:
            query = query.where(Investment.user_id == user_id)
        result = await db.execute(query)
        return result.scalar() or Decimal("0")

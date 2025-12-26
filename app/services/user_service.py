import uuid
import secrets
from datetime import datetime
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
import asyncio
import logging

from app.models import User, Wallet, UserRole
from app.schemas import UserCreate, UserUpdate
from app.core.security import get_password_hash, verify_password
from app.email import email_service

logger = logging.getLogger(__name__)


class UserService:
    @staticmethod
    def generate_referral_code() -> str:
        return secrets.token_urlsafe(8).upper()[:10]
    
    @staticmethod
    async def get_by_id(db: AsyncSession, user_id: str) -> Optional[User]:
        result = await db.execute(
            select(User)
            .options(selectinload(User.wallet))
            .where(User.id == user_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_by_email(db: AsyncSession, email: str) -> Optional[User]:
        result = await db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_by_username(db: AsyncSession, username: str) -> Optional[User]:
        result = await db.execute(select(User).where(User.username == username))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_by_referral_code(db: AsyncSession, referral_code: str) -> Optional[User]:
        result = await db.execute(
            select(User).where(User.referral_code == referral_code)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def create(db: AsyncSession, user_data: UserCreate) -> User:
        # Check if email exists
        existing_email = await UserService.get_by_email(db, user_data.email)
        if existing_email:
            raise ValueError("Email already registered")
        
        # Check if username exists
        existing_username = await UserService.get_by_username(db, user_data.username)
        if existing_username:
            raise ValueError("Username already taken")
        
        # Get referrer if referral code provided
        referred_by_id = None
        referrer = None
        if user_data.referral_code:
            referrer = await UserService.get_by_referral_code(db, user_data.referral_code)
            if referrer:
                referred_by_id = referrer.id
        
        # Create user
        user = User(
            email=user_data.email,
            username=user_data.username,
            hashed_password=get_password_hash(user_data.password),
            full_name=user_data.full_name,
            phone=user_data.phone,
            referral_code=UserService.generate_referral_code(),
            referred_by_id=referred_by_id
        )
        db.add(user)
        await db.flush()
        
        # Create wallet for user
        wallet = Wallet(user_id=user.id)
        db.add(wallet)
        
        await db.commit()
        await db.refresh(user)
        
        # Send welcome email (non-blocking)
        asyncio.create_task(
            UserService._send_welcome_emails(user, referrer)
        )
        
        return user
    
    @staticmethod
    async def _send_welcome_emails(user: User, referrer: Optional[User] = None):
        """Send welcome emails after registration."""
        try:
            if referrer:
                # Send referred welcome email
                await email_service.send_referred_welcome_email(
                    to_email=user.email,
                    username=user.username,
                    referral_code=user.referral_code,
                    referrer_username=referrer.username,
                    created_at=user.created_at
                )
                
                # Notify referrer about new signup
                total_referrals = 1  # Will be calculated properly in production
                await email_service.send_referral_signup_email(
                    to_email=referrer.email,
                    username=referrer.username,
                    referral_code=referrer.referral_code,
                    referred_username=user.username,
                    total_referrals=total_referrals,
                    total_bonus_earned="0.00",
                    bonus_rate="5",  # Default referral bonus rate
                    signup_date=user.created_at
                )
            else:
                # Send regular welcome email
                await email_service.send_welcome_email(
                    to_email=user.email,
                    username=user.username,
                    referral_code=user.referral_code,
                    created_at=user.created_at
                )
        except Exception as e:
            logger.error(f"Failed to send welcome email: {e}")
    
    @staticmethod
    async def authenticate(
        db: AsyncSession, 
        username: str, 
        password: str,
        ip_address: str = "Unknown",
        user_agent: str = "Unknown Device"
    ) -> Optional[User]:
        # Try email first
        user = await UserService.get_by_email(db, username)
        if not user:
            # Try username
            user = await UserService.get_by_username(db, username)
        
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        
        # Update last login
        user.last_login = datetime.utcnow()
        await db.commit()
        
        # Send login notification (non-blocking)
        asyncio.create_task(
            UserService._send_login_notification(user, ip_address, user_agent)
        )
        
        return user
    
    @staticmethod
    async def _send_login_notification(
        user: User, 
        ip_address: str,
        user_agent: str
    ):
        """Send login notification email."""
        try:
            await email_service.send_login_notification(
                to_email=user.email,
                username=user.username,
                login_time=datetime.utcnow(),
                ip_address=ip_address,
                device=user_agent[:50] if user_agent else "Unknown Device",
                location="Unknown Location"  # Would use IP geolocation in production
            )
        except Exception as e:
            logger.error(f"Failed to send login notification: {e}")
    
    @staticmethod
    async def update(db: AsyncSession, user: User, user_data: UserUpdate) -> User:
        update_data = user_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(user, field, value)
        await db.commit()
        await db.refresh(user)
        return user
    
    @staticmethod
    async def get_referrals_count(db: AsyncSession, user_id: str) -> int:
        result = await db.execute(
            select(func.count(User.id)).where(User.referred_by_id == user_id)
        )
        return result.scalar() or 0
    
    @staticmethod
    async def get_all_users(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 100,
        role: Optional[UserRole] = None
    ) -> List[User]:
        query = select(User).options(selectinload(User.wallet))
        if role:
            query = query.where(User.role == role)
        query = query.offset(skip).limit(limit)
        result = await db.execute(query)
        return list(result.scalars().all())
    
    @staticmethod
    async def count_users(db: AsyncSession, role: Optional[UserRole] = None) -> int:
        query = select(func.count(User.id))
        if role:
            query = query.where(User.role == role)
        result = await db.execute(query)
        return result.scalar() or 0
    
    @staticmethod
    async def set_role(db: AsyncSession, user: User, role: UserRole) -> User:
        user.role = role
        await db.commit()
        await db.refresh(user)
        return user
    
    @staticmethod
    async def toggle_active(db: AsyncSession, user: User) -> User:
        user.is_active = not user.is_active
        await db.commit()
        await db.refresh(user)
        return user

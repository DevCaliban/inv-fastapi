"""
Email Service for Ronyate Investment Platform

Provides SMTP-based email sending with Jinja2 templating support.
"""

import smtplib
import asyncio
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.utils import formataddr
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime
import logging

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.config import settings

logger = logging.getLogger(__name__)

# Template directory
TEMPLATE_DIR = Path(__file__).parent / "templates"

# Jinja2 environment
jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATE_DIR)),
    autoescape=select_autoescape(['html', 'xml']),
)


class EmailService:
    """Service for sending emails via SMTP."""
    
    @staticmethod
    def _get_base_context() -> Dict[str, Any]:
        """Get base context for all email templates."""
        return {
            "frontend_url": settings.FRONTEND_URL,
            "app_name": settings.APP_NAME,
            "year": datetime.now().year,
            "support_email": "support@ronyate.com",
        }
    
    @staticmethod
    def _render_template(template_name: str, context: Dict[str, Any]) -> str:
        """Render an email template with context."""
        template = jinja_env.get_template(template_name)
        full_context = {**EmailService._get_base_context(), **context}
        return template.render(**full_context)
    
    @staticmethod
    def _send_email_sync(
        to_email: str,
        subject: str,
        html_content: str,
        to_name: Optional[str] = None
    ) -> bool:
        """Send email synchronously via SMTP."""
        if not settings.EMAIL_ENABLED:
            logger.info(f"Email disabled. Would send to {to_email}: {subject}")
            return True
        
        if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
            logger.warning("SMTP credentials not configured. Email not sent.")
            return False
        
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = formataddr((settings.SMTP_FROM_NAME, settings.SMTP_FROM_EMAIL))
            msg['To'] = formataddr((to_name or to_email, to_email))
            
            # Attach HTML content
            html_part = MIMEText(html_content, 'html', 'utf-8')
            msg.attach(html_part)
            
            # Connect and send
            if settings.SMTP_SSL:
                server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT)
            else:
                server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT)
                if settings.SMTP_TLS:
                    server.starttls()
            
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.SMTP_FROM_EMAIL, [to_email], msg.as_string())
            server.quit()
            
            logger.info(f"Email sent successfully to {to_email}: {subject}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {str(e)}")
            return False
    
    @staticmethod
    async def send_email(
        to_email: str,
        subject: str,
        template_name: str,
        context: Dict[str, Any],
        to_name: Optional[str] = None
    ) -> bool:
        """Send email asynchronously."""
        try:
            # Render template
            html_content = EmailService._render_template(template_name, {
                **context,
                "subject": subject,
            })
            
            # Run in thread pool to not block async loop
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                EmailService._send_email_sync,
                to_email,
                subject,
                html_content,
                to_name
            )
            return result
            
        except Exception as e:
            logger.error(f"Error preparing email for {to_email}: {str(e)}")
            return False
    
    # ==================== WELCOME EMAILS ====================
    
    @staticmethod
    async def send_welcome_email(
        to_email: str,
        username: str,
        referral_code: str,
        created_at: datetime
    ) -> bool:
        """Send welcome email to new user."""
        return await EmailService.send_email(
            to_email=to_email,
            subject="Welcome to Ronyate Investment! 🎉",
            template_name="welcome.html",
            context={
                "username": username,
                "email": to_email,
                "referral_code": referral_code,
                "created_at": created_at.strftime("%B %d, %Y at %I:%M %p"),
            },
            to_name=username
        )
    
    @staticmethod
    async def send_referred_welcome_email(
        to_email: str,
        username: str,
        referral_code: str,
        referrer_username: str,
        created_at: datetime
    ) -> bool:
        """Send welcome email to user who was referred."""
        return await EmailService.send_email(
            to_email=to_email,
            subject=f"Welcome to Ronyate! You were invited by {referrer_username} 🎉",
            template_name="referred_welcome.html",
            context={
                "username": username,
                "email": to_email,
                "referral_code": referral_code,
                "referrer_username": referrer_username,
                "created_at": created_at.strftime("%B %d, %Y at %I:%M %p"),
            },
            to_name=username
        )
    
    # ==================== LOGIN NOTIFICATION ====================
    
    @staticmethod
    async def send_login_notification(
        to_email: str,
        username: str,
        login_time: datetime,
        ip_address: str = "Unknown",
        device: str = "Unknown Device",
        location: str = "Unknown Location"
    ) -> bool:
        """Send login notification email."""
        return await EmailService.send_email(
            to_email=to_email,
            subject="New Login to Your Ronyate Account 🔐",
            template_name="login_notification.html",
            context={
                "username": username,
                "login_time": login_time.strftime("%B %d, %Y at %I:%M %p UTC"),
                "ip_address": ip_address,
                "device": device,
                "location": location,
            },
            to_name=username
        )
    
    # ==================== DEPOSIT EMAILS ====================
    
    @staticmethod
    async def send_deposit_initiated_email(
        to_email: str,
        username: str,
        deposit_id: str,
        amount: str,
        amount_usd: str,
        symbol: str,
        network: str,
        tx_hash: Optional[str],
        created_at: datetime
    ) -> bool:
        """Send deposit initiated notification."""
        return await EmailService.send_email(
            to_email=to_email,
            subject="Deposit Request Received 📥",
            template_name="deposit_initiated.html",
            context={
                "username": username,
                "deposit_id": deposit_id[:8] + "...",
                "amount": amount,
                "amount_usd": amount_usd,
                "symbol": symbol,
                "network": network,
                "tx_hash": tx_hash,
                "created_at": created_at.strftime("%B %d, %Y at %I:%M %p"),
            },
            to_name=username
        )
    
    @staticmethod
    async def send_deposit_confirmed_email(
        to_email: str,
        username: str,
        deposit_id: str,
        amount: str,
        amount_usd: str,
        symbol: str,
        network: str,
        new_balance: str,
        total_deposited: str,
        confirmed_at: datetime
    ) -> bool:
        """Send deposit confirmed notification."""
        return await EmailService.send_email(
            to_email=to_email,
            subject="Deposit Confirmed! ✅ Your funds are ready",
            template_name="deposit_confirmed.html",
            context={
                "username": username,
                "deposit_id": deposit_id[:8] + "...",
                "amount": amount,
                "amount_usd": amount_usd,
                "symbol": symbol,
                "network": network,
                "new_balance": new_balance,
                "total_deposited": total_deposited,
                "confirmed_at": confirmed_at.strftime("%B %d, %Y at %I:%M %p"),
            },
            to_name=username
        )
    
    @staticmethod
    async def send_deposit_rejected_email(
        to_email: str,
        username: str,
        deposit_id: str,
        amount: str,
        amount_usd: str,
        symbol: str,
        network: str,
        admin_note: Optional[str]
    ) -> bool:
        """Send deposit rejected notification."""
        return await EmailService.send_email(
            to_email=to_email,
            subject="Deposit Could Not Be Processed ❌",
            template_name="deposit_rejected.html",
            context={
                "username": username,
                "deposit_id": deposit_id[:8] + "...",
                "amount": amount,
                "amount_usd": amount_usd,
                "symbol": symbol,
                "network": network,
                "admin_note": admin_note,
            },
            to_name=username
        )
    
    # ==================== WITHDRAWAL EMAILS ====================
    
    @staticmethod
    async def send_withdrawal_initiated_email(
        to_email: str,
        username: str,
        withdrawal_id: str,
        amount: str,
        fee: str,
        net_amount: str,
        symbol: str,
        network: str,
        wallet_address: str,
        created_at: datetime
    ) -> bool:
        """Send withdrawal initiated notification."""
        return await EmailService.send_email(
            to_email=to_email,
            subject="Withdrawal Request Submitted 📤",
            template_name="withdrawal_initiated.html",
            context={
                "username": username,
                "withdrawal_id": withdrawal_id[:8] + "...",
                "amount": amount,
                "fee": fee,
                "net_amount": net_amount,
                "symbol": symbol,
                "network": network,
                "wallet_address": wallet_address,
                "created_at": created_at.strftime("%B %d, %Y at %I:%M %p"),
            },
            to_name=username
        )
    
    @staticmethod
    async def send_withdrawal_completed_email(
        to_email: str,
        username: str,
        withdrawal_id: str,
        amount: str,
        fee: str,
        net_amount: str,
        symbol: str,
        network: str,
        wallet_address: str,
        tx_hash: Optional[str],
        remaining_balance: str,
        total_withdrawn: str,
        processed_at: datetime
    ) -> bool:
        """Send withdrawal completed notification."""
        return await EmailService.send_email(
            to_email=to_email,
            subject="Withdrawal Complete! 🎉 Funds sent",
            template_name="withdrawal_completed.html",
            context={
                "username": username,
                "withdrawal_id": withdrawal_id[:8] + "...",
                "amount": amount,
                "fee": fee,
                "net_amount": net_amount,
                "symbol": symbol,
                "network": network,
                "wallet_address": wallet_address,
                "tx_hash": tx_hash,
                "remaining_balance": remaining_balance,
                "total_withdrawn": total_withdrawn,
                "processed_at": processed_at.strftime("%B %d, %Y at %I:%M %p"),
            },
            to_name=username
        )
    
    @staticmethod
    async def send_withdrawal_rejected_email(
        to_email: str,
        username: str,
        withdrawal_id: str,
        amount: str,
        symbol: str,
        network: str,
        new_balance: str,
        admin_note: Optional[str]
    ) -> bool:
        """Send withdrawal rejected notification."""
        return await EmailService.send_email(
            to_email=to_email,
            subject="Withdrawal Request Declined - Funds Refunded 🔄",
            template_name="withdrawal_rejected.html",
            context={
                "username": username,
                "withdrawal_id": withdrawal_id[:8] + "...",
                "amount": amount,
                "symbol": symbol,
                "network": network,
                "new_balance": new_balance,
                "admin_note": admin_note,
            },
            to_name=username
        )
    
    # ==================== INVESTMENT EMAILS ====================
    
    @staticmethod
    async def send_investment_started_email(
        to_email: str,
        username: str,
        investment_id: str,
        plan_name: str,
        amount: str,
        daily_rate: str,
        daily_earning: str,
        duration_days: int,
        total_return_rate: str,
        expected_return: str,
        start_date: datetime,
        end_date: datetime
    ) -> bool:
        """Send investment started notification."""
        return await EmailService.send_email(
            to_email=to_email,
            subject=f"Investment Activated! 🚀 Earning ${daily_earning}/day",
            template_name="investment_started.html",
            context={
                "username": username,
                "investment_id": investment_id[:8] + "...",
                "plan_name": plan_name,
                "amount": amount,
                "daily_rate": daily_rate,
                "daily_earning": daily_earning,
                "duration_days": duration_days,
                "total_return_rate": total_return_rate,
                "expected_return": expected_return,
                "start_date": start_date.strftime("%B %d, %Y"),
                "end_date": end_date.strftime("%B %d, %Y"),
            },
            to_name=username
        )
    
    @staticmethod
    async def send_investment_completed_email(
        to_email: str,
        username: str,
        investment_id: str,
        plan_name: str,
        amount: str,
        total_earnings: str,
        total_returned: str,
        duration_days: int,
        roi: str,
        new_balance: str,
        start_date: datetime,
        end_date: datetime
    ) -> bool:
        """Send investment completed notification."""
        # Calculate potential earnings for reinvestment suggestion
        total_returned_float = float(total_returned)
        potential_earnings = f"{total_returned_float * 0.08 * 14:.2f}"
        
        return await EmailService.send_email(
            to_email=to_email,
            subject=f"Investment Complete! 🎊 You earned ${total_earnings}",
            template_name="investment_completed.html",
            context={
                "username": username,
                "investment_id": investment_id[:8] + "...",
                "plan_name": plan_name,
                "amount": amount,
                "total_earnings": total_earnings,
                "total_returned": total_returned,
                "duration_days": duration_days,
                "roi": roi,
                "new_balance": new_balance,
                "start_date": start_date.strftime("%B %d, %Y"),
                "end_date": end_date.strftime("%B %d, %Y"),
                "potential_earnings": potential_earnings,
            },
            to_name=username
        )
    
    # ==================== REFERRAL EMAILS ====================
    
    @staticmethod
    async def send_referral_signup_email(
        to_email: str,
        username: str,
        referral_code: str,
        referred_username: str,
        total_referrals: int,
        total_bonus_earned: str,
        bonus_rate: str,
        signup_date: datetime
    ) -> bool:
        """Send referral signup notification to referrer."""
        return await EmailService.send_email(
            to_email=to_email,
            subject=f"New Referral Signup! 🎉 {referred_username} joined",
            template_name="referral_signup.html",
            context={
                "username": username,
                "referral_code": referral_code,
                "referred_username": referred_username,
                "total_referrals": total_referrals,
                "total_bonus_earned": total_bonus_earned,
                "bonus_rate": bonus_rate,
                "signup_date": signup_date.strftime("%B %d, %Y at %I:%M %p"),
            },
            to_name=username
        )
    
    @staticmethod
    async def send_referral_bonus_email(
        to_email: str,
        username: str,
        referral_code: str,
        referred_username: str,
        investment_amount: str,
        bonus_rate: str,
        bonus_amount: str,
        new_balance: str,
        total_bonus_earned: str,
        total_referrals: int,
        credited_at: datetime
    ) -> bool:
        """Send referral bonus earned notification."""
        # Calculate example high bonus
        example_high_bonus = f"{10000 * float(bonus_rate) / 100:.2f}"
        
        return await EmailService.send_email(
            to_email=to_email,
            subject=f"Referral Bonus Earned! 💰 +${bonus_amount}",
            template_name="referral_bonus.html",
            context={
                "username": username,
                "referral_code": referral_code,
                "referred_username": referred_username,
                "investment_amount": investment_amount,
                "bonus_rate": bonus_rate,
                "bonus_amount": bonus_amount,
                "new_balance": new_balance,
                "total_bonus_earned": total_bonus_earned,
                "total_referrals": total_referrals,
                "example_high_bonus": example_high_bonus,
                "credited_at": credited_at.strftime("%B %d, %Y at %I:%M %p"),
            },
            to_name=username
        )
    
    # ==================== DAILY EARNINGS EMAIL ====================
    
    @staticmethod
    async def send_daily_earnings_email(
        to_email: str,
        username: str,
        total_daily_earnings: str,
        wallet_balance: str,
        active_investments: int,
        monthly_earnings: str,
        investments: List[Dict[str, str]],
        completing_soon: int = 0
    ) -> bool:
        """Send daily earnings summary."""
        return await EmailService.send_email(
            to_email=to_email,
            subject=f"Daily Earnings Report 📊 +${total_daily_earnings}",
            template_name="daily_earnings.html",
            context={
                "username": username,
                "total_daily_earnings": total_daily_earnings,
                "wallet_balance": wallet_balance,
                "active_investments": active_investments,
                "monthly_earnings": monthly_earnings,
                "investments": investments,
                "completing_soon": completing_soon,
            },
            to_name=username
        )
    
    # ==================== PASSWORD RESET ====================
    
    @staticmethod
    async def send_password_reset_email(
        to_email: str,
        username: str,
        reset_link: str,
        expiry_minutes: int = 30
    ) -> bool:
        """Send password reset email."""
        return await EmailService.send_email(
            to_email=to_email,
            subject="Password Reset Request 🔑",
            template_name="password_reset.html",
            context={
                "username": username,
                "reset_link": reset_link,
                "expiry_minutes": expiry_minutes,
            },
            to_name=username
        )


# Singleton instance
email_service = EmailService()

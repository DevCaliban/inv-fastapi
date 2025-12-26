import asyncio
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import settings
from app.database import AsyncSessionLocal
from app.services import InvestmentService


scheduler = AsyncIOScheduler()


async def calculate_earnings_job():
    """Background job to calculate and credit earnings"""
    print(f"[{datetime.utcnow()}] Starting earnings calculation...")
    
    async with AsyncSessionLocal() as db:
        try:
            processed = await InvestmentService.calculate_and_credit_earnings(db)
            print(f"[{datetime.utcnow()}] Processed {processed} investments")
        except Exception as e:
            print(f"[{datetime.utcnow()}] Error calculating earnings: {e}")


def start_scheduler():
    """Start the background scheduler"""
    scheduler.add_job(
        calculate_earnings_job,
        IntervalTrigger(seconds=settings.EARNINGS_CALCULATION_INTERVAL),
        id="calculate_earnings",
        name="Calculate Investment Earnings",
        replace_existing=True
    )
    scheduler.start()
    print(f"Scheduler started - earnings calculated every {settings.EARNINGS_CALCULATION_INTERVAL} seconds")


def stop_scheduler():
    """Stop the background scheduler"""
    scheduler.shutdown()
    print("Scheduler stopped")

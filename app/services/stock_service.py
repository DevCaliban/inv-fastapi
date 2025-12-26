import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload

from app.models import (
    Stock, StockHolding, StockOrder, StockPriceHistory,
    StockOrderType, StockOrderStatus, Wallet, User, TransactionType
)
from app.schemas import StockCreate, StockUpdate, StockOrderCreate
from app.services.wallet_service import WalletService


class StockService:
    @staticmethod
    async def get_by_id(db: AsyncSession, stock_id: str) -> Optional[Stock]:
        result = await db.execute(
            select(Stock).where(Stock.id == stock_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_by_symbol(db: AsyncSession, symbol: str) -> Optional[Stock]:
        result = await db.execute(
            select(Stock).where(Stock.symbol == symbol.upper())
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_all_active(db: AsyncSession) -> List[Stock]:
        result = await db.execute(
            select(Stock)
            .where(Stock.is_active == True)
            .order_by(Stock.symbol)
        )
        return list(result.scalars().all())
    
    @staticmethod
    async def get_all(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 100,
        active_only: bool = False
    ) -> List[Stock]:
        query = select(Stock)
        if active_only:
            query = query.where(Stock.is_active == True)
        query = query.offset(skip).limit(limit).order_by(Stock.symbol)
        result = await db.execute(query)
        return list(result.scalars().all())
    
    @staticmethod
    async def create(db: AsyncSession, stock_data: StockCreate) -> Stock:
        # Check if symbol exists
        existing = await StockService.get_by_symbol(db, stock_data.symbol)
        if existing:
            raise ValueError(f"Stock with symbol {stock_data.symbol} already exists")
        
        stock = Stock(
            symbol=stock_data.symbol.upper(),
            name=stock_data.name,
            description=stock_data.description,
            current_price=stock_data.current_price,
            previous_price=stock_data.current_price,
            total_shares=stock_data.total_shares,
            available_shares=stock_data.total_shares,
            market_cap=stock_data.current_price * stock_data.total_shares,
            logo_url=stock_data.logo_url
        )
        db.add(stock)
        await db.commit()
        await db.refresh(stock)
        return stock
    
    @staticmethod
    async def update(db: AsyncSession, stock: Stock, stock_data: StockUpdate) -> Stock:
        update_data = stock_data.model_dump(exclude_unset=True)
        
        # Handle price update
        if "current_price" in update_data:
            stock.previous_price = stock.current_price
            new_price = update_data["current_price"]
            if stock.previous_price > 0:
                stock.daily_change = ((new_price - stock.previous_price) / stock.previous_price) * 100
            stock.market_cap = new_price * stock.total_shares
        
        for field, value in update_data.items():
            setattr(stock, field, value)
        
        await db.commit()
        await db.refresh(stock)
        return stock
    
    @staticmethod
    async def update_price(
        db: AsyncSession,
        stock: Stock,
        new_price: Decimal,
        record_history: bool = True
    ) -> Stock:
        """Update stock price and optionally record history"""
        stock.previous_price = stock.current_price
        stock.current_price = new_price
        
        if stock.previous_price > 0:
            stock.daily_change = ((new_price - stock.previous_price) / stock.previous_price) * 100
        
        stock.market_cap = new_price * stock.total_shares
        
        if record_history:
            history = StockPriceHistory(
                stock_id=stock.id,
                open_price=stock.previous_price,
                close_price=new_price,
                high_price=max(stock.previous_price, new_price),
                low_price=min(stock.previous_price, new_price),
                volume=0,
                recorded_at=datetime.utcnow()
            )
            db.add(history)
        
        await db.commit()
        await db.refresh(stock)
        return stock
    
    @staticmethod
    async def delete(db: AsyncSession, stock: Stock) -> bool:
        # Check if stock has holdings
        result = await db.execute(
            select(func.count(StockHolding.id))
            .where(
                and_(
                    StockHolding.stock_id == stock.id,
                    StockHolding.quantity > 0
                )
            )
        )
        holdings_count = result.scalar() or 0
        if holdings_count > 0:
            raise ValueError("Cannot delete stock with active holdings")
        
        await db.delete(stock)
        await db.commit()
        return True
    
    @staticmethod
    async def get_price_history(
        db: AsyncSession,
        stock_id: str,
        limit: int = 100
    ) -> List[StockPriceHistory]:
        result = await db.execute(
            select(StockPriceHistory)
            .where(StockPriceHistory.stock_id == stock_id)
            .order_by(StockPriceHistory.recorded_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
    
    @staticmethod
    async def count_stocks(db: AsyncSession, active_only: bool = False) -> int:
        query = select(func.count(Stock.id))
        if active_only:
            query = query.where(Stock.is_active == True)
        result = await db.execute(query)
        return result.scalar() or 0


class StockHoldingService:
    @staticmethod
    async def get_user_holdings(
        db: AsyncSession,
        user_id: str
    ) -> List[StockHolding]:
        result = await db.execute(
            select(StockHolding)
            .options(selectinload(StockHolding.stock))
            .where(
                and_(
                    StockHolding.user_id == user_id,
                    StockHolding.quantity > 0
                )
            )
        )
        return list(result.scalars().all())
    
    @staticmethod
    async def get_holding(
        db: AsyncSession,
        user_id: str,
        stock_id: str
    ) -> Optional[StockHolding]:
        result = await db.execute(
            select(StockHolding)
            .options(selectinload(StockHolding.stock))
            .where(
                and_(
                    StockHolding.user_id == user_id,
                    StockHolding.stock_id == stock_id
                )
            )
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_portfolio_value(db: AsyncSession, user_id: str) -> Decimal:
        """Calculate total portfolio value for a user"""
        holdings = await StockHoldingService.get_user_holdings(db, user_id)
        total = Decimal("0")
        for holding in holdings:
            if holding.stock:
                total += holding.quantity * holding.stock.current_price
        return total


class StockOrderService:
    @staticmethod
    async def get_by_id(db: AsyncSession, order_id: str) -> Optional[StockOrder]:
        result = await db.execute(
            select(StockOrder)
            .options(selectinload(StockOrder.stock))
            .where(StockOrder.id == order_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_user_orders(
        db: AsyncSession,
        user_id: str,
        status: Optional[StockOrderStatus] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[StockOrder]:
        query = (
            select(StockOrder)
            .options(selectinload(StockOrder.stock))
            .where(StockOrder.user_id == user_id)
        )
        if status:
            query = query.where(StockOrder.status == status)
        query = query.offset(skip).limit(limit).order_by(StockOrder.created_at.desc())
        result = await db.execute(query)
        return list(result.scalars().all())
    
    @staticmethod
    async def create_buy_order(
        db: AsyncSession,
        user: User,
        order_data: StockOrderCreate
    ) -> StockOrder:
        """Create and execute a buy order"""
        # Get stock
        stock = await StockService.get_by_id(db, order_data.stock_id)
        if not stock or not stock.is_active:
            raise ValueError("Invalid or inactive stock")
        
        # Check available shares
        if stock.available_shares < order_data.quantity:
            raise ValueError(f"Only {stock.available_shares} shares available")
        
        # Calculate total cost
        total_amount = stock.current_price * order_data.quantity
        
        # Get user wallet
        wallet = await db.execute(
            select(Wallet).where(Wallet.user_id == user.id)
        )
        wallet = wallet.scalar_one_or_none()
        if not wallet or wallet.balance < total_amount:
            raise ValueError("Insufficient balance")
        
        # Debit wallet
        await WalletService.debit(
            db, wallet, total_amount,
            TransactionType.STOCK_PURCHASE,
            description=f"Bought {order_data.quantity} shares of {stock.symbol}"
        )
        
        # Update stock available shares
        stock.available_shares -= order_data.quantity
        
        # Create or update holding
        holding = await StockHoldingService.get_holding(db, user.id, stock.id)
        if holding:
            # Update average buy price
            total_value = (holding.average_buy_price * holding.quantity) + total_amount
            holding.quantity += order_data.quantity
            holding.average_buy_price = total_value / holding.quantity
            holding.total_invested += total_amount
        else:
            holding = StockHolding(
                user_id=user.id,
                stock_id=stock.id,
                quantity=order_data.quantity,
                average_buy_price=stock.current_price,
                total_invested=total_amount
            )
            db.add(holding)
        
        # Create order record
        order = StockOrder(
            user_id=user.id,
            stock_id=stock.id,
            order_type=StockOrderType.BUY,
            quantity=order_data.quantity,
            price_per_share=stock.current_price,
            total_amount=total_amount,
            status=StockOrderStatus.EXECUTED,
            executed_at=datetime.utcnow()
        )
        db.add(order)
        
        await db.commit()
        
        # Re-fetch with stock relationship loaded
        return await StockOrderService.get_by_id(db, order.id)
    
    @staticmethod
    async def create_sell_order(
        db: AsyncSession,
        user: User,
        order_data: StockOrderCreate
    ) -> StockOrder:
        """Create and execute a sell order"""
        # Get stock
        stock = await StockService.get_by_id(db, order_data.stock_id)
        if not stock or not stock.is_active:
            raise ValueError("Invalid or inactive stock")
        
        # Check user holding
        holding = await StockHoldingService.get_holding(db, user.id, stock.id)
        if not holding or holding.quantity < order_data.quantity:
            raise ValueError("Insufficient shares to sell")
        
        # Calculate total amount
        total_amount = stock.current_price * order_data.quantity
        
        # Get user wallet
        wallet = await db.execute(
            select(Wallet).where(Wallet.user_id == user.id)
        )
        wallet = wallet.scalar_one_or_none()
        
        # Credit wallet
        await WalletService.credit(
            db, wallet, total_amount,
            TransactionType.STOCK_SALE,
            description=f"Sold {order_data.quantity} shares of {stock.symbol}"
        )
        
        # Update stock available shares
        stock.available_shares += order_data.quantity
        
        # Update holding
        holding.quantity -= order_data.quantity
        if holding.quantity == 0:
            holding.average_buy_price = Decimal("0")
            holding.total_invested = Decimal("0")
        
        # Create order record
        order = StockOrder(
            user_id=user.id,
            stock_id=stock.id,
            order_type=StockOrderType.SELL,
            quantity=order_data.quantity,
            price_per_share=stock.current_price,
            total_amount=total_amount,
            status=StockOrderStatus.EXECUTED,
            executed_at=datetime.utcnow()
        )
        db.add(order)
        
        await db.commit()
        
        # Re-fetch with stock relationship loaded
        return await StockOrderService.get_by_id(db, order.id)
    
    @staticmethod
    async def create_order(
        db: AsyncSession,
        user: User,
        order_data: StockOrderCreate
    ) -> StockOrder:
        """Route order to appropriate handler"""
        if order_data.order_type == StockOrderType.BUY:
            return await StockOrderService.create_buy_order(db, user, order_data)
        else:
            return await StockOrderService.create_sell_order(db, user, order_data)

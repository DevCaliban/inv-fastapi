from typing import List, Optional

from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_session
from app.schemas import (
    StockResponse, StockHoldingResponse, StockOrderCreate, StockOrderResponse,
    StockPriceHistoryResponse
)
from app.services.stock_service import (
    StockService, StockHoldingService, StockOrderService
)
from app.api.dependencies import get_current_user
from app.models import User, StockOrderStatus

router = APIRouter(prefix="/stocks", tags=["Stocks"])


# ============== STOCKS ==============

@router.get("", response_model=List[StockResponse])
async def get_stocks(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_async_session)
):
    """Get all active stocks"""
    stocks = await StockService.get_all(db, skip=skip, limit=limit, active_only=True)
    return stocks


@router.get("/{stock_id}", response_model=StockResponse)
async def get_stock(
    stock_id: str,
    db: AsyncSession = Depends(get_async_session)
):
    """Get stock by ID"""
    stock = await StockService.get_by_id(db, stock_id)
    if not stock or not stock.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stock not found"
        )
    return stock


@router.get("/{stock_id}/history", response_model=List[StockPriceHistoryResponse])
async def get_stock_price_history(
    stock_id: str,
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_async_session)
):
    """Get stock price history"""
    stock = await StockService.get_by_id(db, stock_id)
    if not stock:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stock not found"
        )
    
    history = await StockService.get_price_history(db, stock_id, limit=limit)
    return history


# ============== USER HOLDINGS ==============

@router.get("/portfolio/holdings", response_model=List[StockHoldingResponse])
async def get_my_holdings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get current user's stock holdings"""
    holdings = await StockHoldingService.get_user_holdings(db, current_user.id)
    
    # Add computed fields
    result = []
    for holding in holdings:
        current_value = Decimal(holding.quantity) * holding.stock.current_price
        profit_loss = current_value - holding.total_invested
        profit_loss_pct = (profit_loss / holding.total_invested * 100) if holding.total_invested > 0 else Decimal("0")
        
        result.append(StockHoldingResponse(
            id=holding.id,
            user_id=holding.user_id,
            stock_id=holding.stock_id,
            quantity=holding.quantity,
            average_buy_price=holding.average_buy_price,
            total_invested=holding.total_invested,
            current_value=current_value,
            profit_loss=profit_loss,
            profit_loss_percentage=profit_loss_pct,
            stock=holding.stock
        ))
    
    return result


@router.get("/portfolio/value")
async def get_portfolio_value(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get total portfolio value"""
    value = await StockHoldingService.get_portfolio_value(db, current_user.id)
    return {"portfolio_value": value}


# ============== STOCK ORDERS ==============

@router.post("/orders", response_model=StockOrderResponse, status_code=status.HTTP_201_CREATED)
async def create_stock_order(
    order_data: StockOrderCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Create a new stock order (buy or sell)"""
    try:
        order = await StockOrderService.create_order(db, current_user, order_data)
        return order
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/orders", response_model=List[StockOrderResponse])
async def get_my_orders(
    status: Optional[StockOrderStatus] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get current user's stock orders"""
    orders = await StockOrderService.get_user_orders(
        db, current_user.id, status=status, skip=skip, limit=limit
    )
    return orders


@router.get("/orders/{order_id}", response_model=StockOrderResponse)
async def get_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session)
):
    """Get specific order"""
    order = await StockOrderService.get_by_id(db, order_id)
    if not order or order.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found"
        )
    return order

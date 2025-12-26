from fastapi import APIRouter
from .auth import router as auth_router
from .users import router as users_router
from .investments import router as investments_router
from .deposits import router as deposits_router
from .withdrawals import router as withdrawals_router
from .stocks import router as stocks_router
from .admin import router as admin_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(investments_router)
api_router.include_router(deposits_router)
api_router.include_router(withdrawals_router)
api_router.include_router(stocks_router)
api_router.include_router(admin_router)

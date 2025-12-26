import os
from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional
from functools import lru_cache

# Base directory
BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "Ronyate Investment"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    SECRET_KEY: str = "your-super-secret-key-change-in-production"
    FRONTEND_URL: str = "http://localhost:3000"
    
    # Database - SQLite (works on shared hosting)
    DATABASE_PATH: str = str(BASE_DIR / "data" / "investment.db")
    
    @property
    def DATABASE_URL(self) -> str:
        return f"sqlite+aiosqlite:///{self.DATABASE_PATH}"
    
    @property
    def DATABASE_SYNC_URL(self) -> str:
        return f"sqlite:///{self.DATABASE_PATH}"
    
    # JWT Settings
    JWT_SECRET_KEY: str = "jwt-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Admin
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "admin123"
    ADMIN_EMAIL: str = "admin@ronyate.com"
    
    # Earnings calculation interval (in seconds)
    EARNINGS_CALCULATION_INTERVAL: int = 3600  # 1 hour
    
    # SMTP Email Settings
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = "devcaliban@gmail.com"
    SMTP_PASSWORD: str = "himvufupwwuqildz"
    SMTP_FROM_EMAIL: str = "devcaliban@gmail.com"
    SMTP_FROM_NAME: str = "Ronyate Investment"
    SMTP_TLS: bool = True
    SMTP_SSL: bool = False
    SMTP_TIMEOUT: int = 10  # seconds
    
    # Email feature toggle
    EMAIL_ENABLED: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

# Ensure data directory exists
os.makedirs(Path(settings.DATABASE_PATH).parent, exist_ok=True)

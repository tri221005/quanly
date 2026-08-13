import os
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "nha_may_bot.db"

    # Pricing Config (Có thể thay đổi dễ dàng)
    PRICE_XE_NGAY: int = 4000  # Giá gửi xe ngày (VNĐ)
    PRICE_VE_THANG: int = 100000  # Giá vé tháng (VNĐ)

    # System
    DEBUG: bool = True
    APP_NAME: str = "Nhà Máy Bot Quản Lý"

    # AI / External APIs
    OPENAI_API_KEY: str | None = None

    class Config:
        env_file = ".env"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

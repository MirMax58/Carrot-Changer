# Налаштування застосунку та статуси, які мають збігатися з обмеженнями PostgreSQL.

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-key")
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = os.getenv("DB_PORT", "5432")
    DB_NAME = os.getenv("DB_NAME", "exchange_platform_db")
    DB_USER = os.getenv("DB_USER", "postgres")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")

    REQUEST_PENDING = os.getenv("REQUEST_PENDING", "pending")
    REQUEST_ACCEPTED = os.getenv("REQUEST_ACCEPTED", "accepted")
    REQUEST_REJECTED = os.getenv("REQUEST_REJECTED", "rejected")
    DEAL_ACTIVE = os.getenv("DEAL_ACTIVE", "in_progress")
    DEAL_COMPLETED = os.getenv("DEAL_COMPLETED", "completed")

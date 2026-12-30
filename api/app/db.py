from datetime import datetime
from decimal import Decimal
from sqlalchemy import BigInteger, DateTime, Integer, Numeric, String, Text, func
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from .config import settings
engine = create_async_engine(settings.database_url, pool_pre_ping=True)
Session = async_sessionmaker(engine, expire_on_commit=False)
class Base(DeclarativeBase): pass
class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    date_created: Mapped[datetime | None] = mapped_column(DateTime)
    date_modified: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    status: Mapped[str | None] = mapped_column(String(32))
    customer: Mapped[str | None] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(200))
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    currency: Mapped[str | None] = mapped_column(String(8))
    items: Mapped[str | None] = mapped_column(Text)
    shipping_address: Mapped[str | None] = mapped_column(Text)
    target_status: Mapped[str | None] = mapped_column(String(32))
    tracking_number: Mapped[str | None] = mapped_column(String(100))
    sync_status: Mapped[str | None] = mapped_column(String(10), index=True)
    sync_error: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    parent_id: Mapped[int] = mapped_column(BigInteger, default=0)
    sku: Mapped[str | None] = mapped_column(String(100), index=True)
    name: Mapped[str | None] = mapped_column(String(300))
    stock_quantity: Mapped[int | None] = mapped_column(Integer)
    target_stock: Mapped[int | None] = mapped_column(Integer)
    sync_status: Mapped[str | None] = mapped_column(String(10), index=True)
    sync_error: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
class MedusaId(Base):
    """Donne à chaque identifiant texte de Medusa un numéro utilisable dans products et Excel."""
    __tablename__ = "medusa_ids"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    medusa_id: Mapped[str] = mapped_column(String(64), unique=True)
class MedusaOrder(Base):
    __tablename__ = "medusa_orders"
    display_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    medusa_id: Mapped[str] = mapped_column(String(64))
class SyncState(Base):
    __tablename__ = "sync_state"
    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(String(100))

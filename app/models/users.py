import uuid
from datetime import datetime
from typing import Optional, List
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base

class Role(Base):
    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    role_name: Mapped[str] = mapped_column(String(50), unique=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # List of permission keys (see app/core/permissions.py). "*" = all permissions.
    permissions: Mapped[list] = mapped_column(JSON, default=list)
    color: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    users: Mapped[List["User"]] = relationship("User", back_populates="role")

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(String(150), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    hashed_password: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    
    phone_number: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    fcm_token: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    role_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("roles.id", ondelete="SET NULL"), nullable=True)
    role: Mapped[Optional["Role"]] = relationship("Role", back_populates="users", lazy="selectin")
    
    ss_login: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    firebase_uid: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    last_analytics_sync: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    profile_image_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    default_donation_account: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", index=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    deletion_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    deleted_email: Mapped[Optional[str]] = mapped_column(String(254), nullable=True)

    payment_accounts: Mapped[List["UserPaymentAccount"]] = relationship("UserPaymentAccount", back_populates="user", cascade="all, delete-orphan")

class UserPaymentAccount(Base):
    __tablename__ = "user_payment_accounts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    user: Mapped["User"] = relationship("User", back_populates="payment_accounts")
    
    account_type: Mapped[str] = mapped_column(String(20)) # M-Pesa, Card, PayPal
    provider: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    account_number: Mapped[str] = mapped_column(String(100))
    extra_data: Mapped[dict] = mapped_column(JSON, default=dict)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class UserNotificationState(Base):
    __tablename__ = "user_notification_states"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    deleted_ids: Mapped[list] = mapped_column(JSON, default=list)
    read_ids: Mapped[list] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

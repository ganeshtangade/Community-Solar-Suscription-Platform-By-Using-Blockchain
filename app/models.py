from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    DateTime,
    ForeignKey,
    UniqueConstraint
)

from sqlalchemy.orm import relationship

from app.database import Base


# =========================================================
# USER
# =========================================================

class User(Base):

    __tablename__ = "users"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    name = Column(
        String(100),
        nullable=False
    )

    email = Column(
        String(100),
        unique=True,
        nullable=False
    )

    phone = Column(
        String(20),
        nullable=False
    )

    address = Column(
        String(300),
        nullable=False
    )

    password = Column(
        String(255),
        nullable=False
    )
    role = Column(
        String(20),
        nullable=False,
        default="subscriber"
    )

    subscriptions = relationship(
        "Subscription",
        back_populates="user"
    )


# =========================================================
# SUBSCRIPTION PLAN
# =========================================================

class SubscriptionPlan(Base):

    __tablename__ = "subscription_plans"

    plan_id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    plan_name = Column(
        String(100),
        nullable=False
    )

    monthly_fee = Column(
        Float,
        nullable=False
    )

    energy_share = Column(
        Float,
        nullable=False
    )

    share_kw = Column(
        Float,
        nullable=False,
        default=1.0
    )

    description = Column(
        String(500),
        nullable=True
    )

    subscriptions = relationship(
        "Subscription",
        back_populates="plan"
    )


# =========================================================
# SOLAR PROJECT
# =========================================================

class SolarProject(Base):

    __tablename__ = "solar_projects"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    project_name = Column(
        String(100),
        nullable=False
    )

    description = Column(
        String(500),
        nullable=True
    )

    location = Column(
        String(200),
        nullable=False
    )

    capacity_kw = Column(
        Float,
        nullable=False
    )

    total_panels = Column(
        Integer,
        nullable=False
    )

    energy_rate = Column(
        Float,
        nullable=False
    )

    status = Column(
        String(50),
        default="Active"
    )

    owner_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

    subscriptions = relationship(
        "Subscription",
        back_populates="project"
    )

    energy_generations = relationship(
        "EnergyGeneration",
        back_populates="project"
    )


# =========================================================
# SUBSCRIPTION
# =========================================================

class Subscription(Base):

    __tablename__ = "subscriptions"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False
    )

    plan_id = Column(
        Integer,
        ForeignKey("subscription_plans.plan_id"),
        nullable=False
    )

    project_id = Column(
        Integer,
        ForeignKey("solar_projects.id"),
        nullable=False
    )

    status = Column(
        String(50),
        default="Active"
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

    user = relationship(
        "User",
        back_populates="subscriptions"
    )

    plan = relationship(
        "SubscriptionPlan",
        back_populates="subscriptions"
    )

    project = relationship(
        "SolarProject",
        back_populates="subscriptions"
    )

    allocations = relationship(
        "EnergyAllocation",
        back_populates="subscription"
    )

    payments = relationship(
        "Payment",
        back_populates="subscription"
    )


# =========================================================
# ENERGY GENERATION
# =========================================================

class EnergyGeneration(Base):

    __tablename__ = "energy_generations"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    project_id = Column(
        Integer,
        ForeignKey("solar_projects.id"),
        nullable=False
    )

    power_kw = Column(
        Float,
        nullable=False
    )

    energy_kwh = Column(
        Float,
        nullable=False
    )

    unallocated_kwh = Column(
        Float,
        default=0
    )

    recorded_at = Column(
        DateTime,
        default=datetime.utcnow
    )

    project = relationship(
        "SolarProject",
        back_populates="energy_generations"
    )

    allocations = relationship(
        "EnergyAllocation",
        back_populates="generation"
    )


# =========================================================
# ENERGY ALLOCATION
# =========================================================

class EnergyAllocation(Base):

    __tablename__ = "energy_allocations"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    __table_args__ = (
        UniqueConstraint(
            "generation_id",
            "subscription_id",
            name="uq_generation_subscription"
        ),
    )

    generation_id = Column(
        Integer,
        ForeignKey("energy_generations.id"),
        nullable=False
    )

    subscription_id = Column(
        Integer,
        ForeignKey("subscriptions.id"),
        nullable=False
    )

    allocated_kwh = Column(
        Float,
        nullable=False
    )

    allocated_at = Column(
        DateTime,
        default=datetime.utcnow
    )

    verification_status = Column(
        String(50),
        default="Pending"
    )

    blockchain_hash = Column(
        String(255),
        nullable=True
    )

    generation = relationship(
        "EnergyGeneration",
        back_populates="allocations"
    )

    subscription = relationship(
        "Subscription",
        back_populates="allocations"
    )

    __table_args__ = (
         UniqueConstraint("generation_id", "subscription_id", name="uq_gen_sub"),
    )


# =========================================================
# PAYMENT
# =========================================================

class Payment(Base):

    __tablename__ = "payments"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    subscription_id = Column(
        Integer,
        ForeignKey("subscriptions.id"),
        nullable=False
    )

    amount = Column(
        Float,
        nullable=False
    )

    currency = Column(
        String(10),
        default="INR"
    )

    stripe_session_id = Column(
        String(255),
        unique=True,
        nullable=False
    )

    payment_status = Column(
        String(50),
        default="Pending"
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

    subscription = relationship(
        "Subscription",
        back_populates="payments"
    )
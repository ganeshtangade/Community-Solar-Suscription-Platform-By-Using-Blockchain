from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


# ---------------- USERS ----------------

class UserCreate(BaseModel):
    name: str
    email: str
    phone: str
    address: str
    password: str
    role: str = "subscriber"


class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    password: Optional[str] = None


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    phone: Optional[str] = None
    address: Optional[str] = None
    role: str = "subscriber"

    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ---------------- PLANS ----------------

class SubscriptionPlanCreate(BaseModel):
    plan_name: str
    monthly_fee: float
    energy_share: float
    share_kw: float = 1.0
    description: Optional[str] = None


class SubscriptionPlanResponse(BaseModel):
    plan_id: int
    plan_name: str
    monthly_fee: float
    energy_share: float
    share_kw: float = 1.0
    description: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# ---------------- PROJECTS ----------------

class SolarProjectCreate(BaseModel):
    project_name: str
    description: Optional[str] = None
    location: str
    capacity_kw: float
    total_panels: int
    energy_rate: float
    status: str = "Active"


class SolarProjectUpdate(BaseModel):
    project_name: Optional[str] = None
    description: Optional[str] = None
    location: Optional[str] = None
    capacity_kw: Optional[float] = None
    total_panels: Optional[int] = None
    energy_rate: Optional[float] = None
    status: Optional[str] = None


class SolarProjectResponse(BaseModel):
    id: int
    project_name: str
    description: Optional[str]
    location: str
    capacity_kw: float
    total_panels: int
    energy_rate: float
    status: str
    owner_id: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------------- SUBSCRIPTIONS ----------------

class SubscriptionCreate(BaseModel):
    user_id: int
    plan_id: int
    project_id: int
    status: str = "Active"


class SubscriptionResponse(BaseModel):
    id: int
    user_id: int
    plan_id: int
    project_id: int
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------------- ENERGY ----------------

class EnergyGenerationCreate(BaseModel):
    project_id: int
    power_kw: float
    energy_kwh: float


class EnergyGenerationResponse(BaseModel):
    id: int
    project_id: int
    power_kw: float
    energy_kwh: float
    unallocated_kwh: Optional[float] = 0
    recorded_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EnergyAllocationCreate(BaseModel):
    generation_id: int
    subscription_id: int


class EnergyAllocationResponse(BaseModel):
    id: int
    generation_id: int
    subscription_id: int
    allocated_kwh: float
    allocated_at: datetime
    verification_status: str
    blockchain_hash: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# ---------------- PAYMENTS ----------------

class PaymentResponse(BaseModel):
    id: int
    subscription_id: int
    amount: float
    currency: str
    stripe_session_id: str
    payment_status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
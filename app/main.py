import os

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    BackgroundTasks
)
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.database import engine, Base, get_db
from app import models, schemas, crud
from app.payment_router import router as payment_router
from app.security import (
    verify_password,
    create_token,
    get_current_user,
    require_role
)
from app.services.allocation import allocate_generation
from app.services.chain_sync import submit_pending


# =========================================================
# DATABASE
# =========================================================

Base.metadata.create_all(bind=engine)


# =========================================================
# FASTAPI APP
# =========================================================

app = FastAPI(
    title="Community Solar Subscription Platform",
    description="Blockchain-based Community Solar Subscription Platform API",
    version="2.0.0"
)


# =========================================================
# CORS
# =========================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_URL", "http://localhost:5173")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(payment_router)


# =========================================================
# HELPERS
# =========================================================

def farmer_project_ids(db: Session, user) -> set:
    """IDs of the solar projects owned by this farmer."""
    rows = db.query(models.SolarProject.id).filter(
        models.SolarProject.owner_id == user.id
    ).all()
    return {row[0] for row in rows}


def check_project_access(db: Session, user, project_id: int):
    """Admin can see everything. A farmer can only see their own projects."""
    if user.role == "admin":
        return
    if user.role == "farmer" and project_id in farmer_project_ids(db, user):
        return
    raise HTTPException(status_code=403, detail="You are not allowed to do this")


# =========================================================
# ROOT
# =========================================================

@app.get("/")
def root():
    return {"message": "Community Solar Subscription Platform API is running"}


# =========================================================
# AUTH
# =========================================================

@app.post("/login", response_model=schemas.TokenResponse)
def login(
    data: schemas.LoginRequest,
    db: Session = Depends(get_db)
):
    user = crud.get_user_by_email(db, data.email)

    if not user or not verify_password(data.password, user.password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    return {
        "access_token": create_token(user.id),
        "user": user
    }


# =========================================================
# USERS
# =========================================================

@app.post("/users", response_model=schemas.UserResponse)
def create_user(
    user: schemas.UserCreate,
    db: Session = Depends(get_db)
):
    # nobody can register as admin from the website
    if user.role not in ("subscriber", "farmer"):
        raise HTTPException(status_code=400, detail="Role must be subscriber or farmer")

    if len(user.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")

    if crud.get_user_by_email(db, user.email):
        raise HTTPException(status_code=400, detail="Email already registered")

    return crud.create_user(db, user)


@app.get("/users", response_model=list[schemas.UserResponse])
def get_users(
    db: Session = Depends(get_db),
    _=Depends(require_role("admin"))
):
    return crud.get_users(db)


@app.get("/users/{user_id}", response_model=schemas.UserResponse)
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    current=Depends(get_current_user)
):
    if current.id != user_id and current.role != "admin":
        raise HTTPException(status_code=403, detail="You are not allowed to do this")

    user = crud.get_user(db, user_id)

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return user


# =========================================================
# SUBSCRIPTION PLANS
# =========================================================

@app.post("/plans", response_model=schemas.SubscriptionPlanResponse)
def create_plan(
    plan: schemas.SubscriptionPlanCreate,
    db: Session = Depends(get_db),
    _=Depends(require_role("admin"))
):
    return crud.create_plan(db, plan)


@app.get("/plans", response_model=list[schemas.SubscriptionPlanResponse])
def get_plans(db: Session = Depends(get_db)):
    return crud.get_plans(db)


@app.get("/plans/{plan_id}", response_model=schemas.SubscriptionPlanResponse)
def get_plan(plan_id: int, db: Session = Depends(get_db)):
    plan = crud.get_plan(db, plan_id)

    if not plan:
        raise HTTPException(status_code=404, detail="Subscription plan not found")

    return plan


# =========================================================
# SOLAR PROJECTS
# (/projects/mine must stay ABOVE /projects/{project_id})
# =========================================================

@app.post("/projects", response_model=schemas.SolarProjectResponse)
def create_project(
    project: schemas.SolarProjectCreate,
    db: Session = Depends(get_db),
    current=Depends(require_role("farmer", "admin"))
):
    return crud.create_project(db, project, owner_id=current.id)


@app.get("/projects", response_model=list[schemas.SolarProjectResponse])
def get_projects(db: Session = Depends(get_db)):
    return crud.get_projects(db)


@app.get("/projects/mine", response_model=list[schemas.SolarProjectResponse])
def my_projects(
    db: Session = Depends(get_db),
    current=Depends(require_role("farmer", "admin"))
):
    return db.query(models.SolarProject).filter(
        models.SolarProject.owner_id == current.id
    ).all()


@app.get("/projects/{project_id}", response_model=schemas.SolarProjectResponse)
def get_project(project_id: int, db: Session = Depends(get_db)):
    project = crud.get_project(db, project_id)

    if not project:
        raise HTTPException(status_code=404, detail="Solar project not found")

    return project


# =========================================================
# SUBSCRIPTIONS
# =========================================================

@app.post("/subscriptions", response_model=schemas.SubscriptionResponse)
def create_subscription(
    subscription: schemas.SubscriptionCreate,
    db: Session = Depends(get_db),
    current=Depends(get_current_user)
):
    if subscription.user_id != current.id:
        raise HTTPException(status_code=403, detail="You can only subscribe for yourself")

    if not crud.get_project(db, subscription.project_id):
        raise HTTPException(status_code=404, detail="Solar project not found")

    if not crud.get_plan(db, subscription.plan_id):
        raise HTTPException(status_code=404, detail="Subscription plan not found")

    return crud.create_subscription(db, subscription)


@app.get("/subscriptions", response_model=list[schemas.SubscriptionResponse])
def get_subscriptions(
    db: Session = Depends(get_db),
    current=Depends(require_role("admin", "farmer"))
):
    subscriptions = crud.get_subscriptions(db)

    # a farmer only sees subscriptions of their own projects
    if current.role == "farmer":
        mine = farmer_project_ids(db, current)
        subscriptions = [s for s in subscriptions if s.project_id in mine]

    return subscriptions


@app.get("/subscriptions/{subscription_id}", response_model=schemas.SubscriptionResponse)
def get_subscription(
    subscription_id: int,
    db: Session = Depends(get_db),
    current=Depends(get_current_user)
):
    subscription = crud.get_subscription(db, subscription_id)

    if not subscription:
        raise HTTPException(status_code=404, detail="Subscription not found")

    if subscription.user_id != current.id:
        check_project_access(db, current, subscription.project_id)

    return subscription


@app.delete("/subscriptions/{subscription_id}")
def delete_subscription(
    subscription_id: int,
    db: Session = Depends(get_db),
    current=Depends(get_current_user)
):
    subscription = crud.get_subscription(db, subscription_id)

    if not subscription:
        raise HTTPException(status_code=404, detail="Subscription not found")

    if subscription.user_id != current.id and current.role != "admin":
        raise HTTPException(status_code=403, detail="You are not allowed to do this")

    crud.delete_subscription(db, subscription_id)

    return {"message": "Subscription deleted successfully"}


# =========================================================
# ENERGY GENERATION
# Saving a record shares the energy automatically and
# writes the proof to the blockchain in the background.
# =========================================================

@app.post("/energy-generation", response_model=schemas.EnergyGenerationResponse)
def create_energy_generation(
    generation: schemas.EnergyGenerationCreate,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    current=Depends(require_role("farmer", "admin"))
):
    project = crud.get_project(db, generation.project_id)

    if not project:
        raise HTTPException(status_code=404, detail="Solar project not found")

    if current.role == "farmer" and project.owner_id != current.id:
        raise HTTPException(status_code=403, detail="This is not your project")

    if generation.energy_kwh <= 0:
        raise HTTPException(status_code=400, detail="energy_kwh must be greater than 0")

    if generation.power_kw < 0:
        raise HTTPException(status_code=400, detail="power_kw cannot be negative")

    gen = crud.create_energy_generation(db, generation)

    allocate_generation(db, gen)              # fair pro-rata split
    background.add_task(submit_pending, gen.id)   # blockchain, without waiting

    db.refresh(gen)
    return gen


@app.get("/energy-generation", response_model=list[schemas.EnergyGenerationResponse])
def get_energy_generations(
    db: Session = Depends(get_db),
    current=Depends(require_role("admin", "farmer"))
):
    records = crud.get_energy_generations(db)

    if current.role == "farmer":
        mine = farmer_project_ids(db, current)
        records = [r for r in records if r.project_id in mine]

    return records


@app.get("/energy-generation/{generation_id}", response_model=schemas.EnergyGenerationResponse)
def get_energy_generation(
    generation_id: int,
    db: Session = Depends(get_db),
    current=Depends(require_role("admin", "farmer"))
):
    generation = crud.get_energy_generation(db, generation_id)

    if not generation:
        raise HTTPException(status_code=404, detail="Energy generation record not found")

    check_project_access(db, current, generation.project_id)

    return generation


# =========================================================
# ENERGY ALLOCATION (read-only, the engine creates them)
# =========================================================

@app.get("/energy-allocation", response_model=list[schemas.EnergyAllocationResponse])
def get_energy_allocations(
    db: Session = Depends(get_db),
    _=Depends(require_role("admin"))
):
    return crud.get_energy_allocations(db)


@app.get("/energy-allocation/{allocation_id}", response_model=schemas.EnergyAllocationResponse)
def get_energy_allocation(
    allocation_id: int,
    db: Session = Depends(get_db),
    _=Depends(require_role("admin"))
):
    allocation = crud.get_energy_allocation(db, allocation_id)

    if not allocation:
        raise HTTPException(status_code=404, detail="Energy allocation not found")

    return allocation


@app.delete("/energy-allocation/{allocation_id}")
def delete_energy_allocation(
    allocation_id: int,
    db: Session = Depends(get_db),
    _=Depends(require_role("admin"))
):
    allocation = crud.get_energy_allocation(db, allocation_id)

    if not allocation:
        raise HTTPException(status_code=404, detail="Energy allocation not found")

    if allocation.verification_status != "Failed":
        raise HTTPException(status_code=400, detail="Only failed allocations can be deleted")

    db.delete(allocation)
    db.commit()

    return {
        "message": "Failed energy allocation deleted successfully",
        "allocation_id": allocation_id
    }


@app.get("/projects/{project_id}/generation", response_model=list[schemas.EnergyAllocationResponse])
def get_project_generation_allocations(
    project_id: int,
    db: Session = Depends(get_db),
    current=Depends(require_role("admin", "farmer"))
):
    check_project_access(db, current, project_id)

    return db.query(models.EnergyAllocation).join(
        models.EnergyGeneration
    ).filter(
        models.EnergyGeneration.project_id == project_id
    ).all()


# =========================================================
# SUBSCRIBER DASHBOARD (always the logged-in user)
# =========================================================

@app.get("/dashboard/me")
def get_user_dashboard(
    db: Session = Depends(get_db),
    current=Depends(get_current_user)
):
    user = current

    subscriptions = db.query(models.Subscription).filter(
        models.Subscription.user_id == user.id
    ).all()

    dashboard_data = []

    for subscription in subscriptions:

        plan = db.query(models.SubscriptionPlan).filter(
            models.SubscriptionPlan.plan_id == subscription.plan_id
        ).first()

        project = db.query(models.SolarProject).filter(
            models.SolarProject.id == subscription.project_id
        ).first()

        payments = db.query(models.Payment).filter(
            models.Payment.subscription_id == subscription.id
        ).all()

        allocations = db.query(models.EnergyAllocation).filter(
            models.EnergyAllocation.subscription_id == subscription.id
        ).all()

        dashboard_data.append({
            "subscription_id": subscription.id,
            "subscription_status": subscription.status,

            "plan": {
                "plan_id": plan.plan_id if plan else None,
                "plan_name": plan.plan_name if plan else None,
                "monthly_fee": plan.monthly_fee if plan else None,
                "energy_share": plan.energy_share if plan else None,
                "share_kw": plan.share_kw if plan else None
            },

            "solar_project": {
                "project_id": project.id if project else None,
                "project_name": project.project_name if project else None,
                "location": project.location if project else None,
                "capacity_kw": project.capacity_kw if project else None,
                "energy_rate": project.energy_rate if project else None
            },

            "payments": [
                {
                    "payment_id": p.id,
                    "amount": p.amount,
                    "currency": p.currency,
                    "status": p.payment_status,
                    "stripe_session_id": p.stripe_session_id
                }
                for p in payments
            ],

            "energy_allocations": [
                {
                    "allocation_id": a.id,
                    "generation_id": a.generation_id,
                    "allocated_kwh": a.allocated_kwh,
                    "verification_status": a.verification_status,
                    "blockchain_hash": a.blockchain_hash,
                    "allocated_at": a.allocated_at
                }
                for a in allocations
            ]
        })

    return {
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "phone": user.phone,
            "address": user.address
        },
        "subscriptions": dashboard_data
    }


# =========================================================
# PAYMENT REDIRECT PAGES
# =========================================================

@app.get("/payment-success")
def payment_success():
    return {"message": "Payment successful. Please verify the payment."}


@app.get("/payment-cancel")
def payment_cancel():
    return {"message": "Payment was cancelled."}
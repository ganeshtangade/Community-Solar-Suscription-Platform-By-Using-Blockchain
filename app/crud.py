from sqlalchemy.orm import Session

from app import models, schemas

from app.security import hash_password


# =========================================================
# USERS
# =========================================================

def create_user(
    db: Session,
    user: schemas.UserCreate
):

    db_user = models.User(
        name=user.name,
        email=user.email,
        phone=user.phone,
        address=user.address,
        password=hash_password(user.password),
        role=user.role
    )

    db.add(db_user)

    db.commit()

    db.refresh(db_user)

    return db_user


def get_users(
    db: Session
):

    return db.query(
        models.User
    ).all()


def get_user(
    db: Session,
    user_id: int
):

    return db.query(
        models.User
    ).filter(
        models.User.id == user_id
    ).first()


def get_user_by_email(
    db: Session,
    email: str
):

    return db.query(
        models.User
    ).filter(
        models.User.email == email
    ).first()


# =========================================================
# SUBSCRIPTION PLANS
# =========================================================

def create_plan(
    db: Session,
    plan: schemas.SubscriptionPlanCreate
):

    db_plan = models.SubscriptionPlan(
        plan_name=plan.plan_name,
        monthly_fee=plan.monthly_fee,
        energy_share=plan.energy_share,
        share_kw=plan.share_kw,
        description=plan.description
    )

    db.add(db_plan)

    db.commit()

    db.refresh(db_plan)

    return db_plan


def get_plans(
    db: Session
):

    return db.query(
        models.SubscriptionPlan
    ).all()


def get_plan(
    db: Session,
    plan_id: int
):

    return db.query(
        models.SubscriptionPlan
    ).filter(
        models.SubscriptionPlan.plan_id == plan_id
    ).first()


# =========================================================
# SOLAR PROJECTS
# =========================================================

def create_project(
    db: Session,
    project: schemas.SolarProjectCreate
):

    db_project = models.SolarProject(

        project_name=project.project_name,

        description=project.description,

        location=project.location,

        capacity_kw=project.capacity_kw,

        total_panels=project.total_panels,

        energy_rate=project.energy_rate,

        status=project.status
    )

    db.add(db_project)

    db.commit()

    db.refresh(db_project)

    return db_project


def get_projects(
    db: Session
):

    return db.query(
        models.SolarProject
    ).all()


def get_project(
    db: Session,
    project_id: int
):

    return db.query(
        models.SolarProject
    ).filter(
        models.SolarProject.id == project_id
    ).first()


# =========================================================
# SUBSCRIPTIONS
# =========================================================

def create_project(
    db: Session,
    project: schemas.SolarProjectCreate,
    owner_id: int | None = None
):
    db_project = models.SolarProject(
        project_name=project.project_name,
        description=project.description,
        location=project.location,
        capacity_kw=project.capacity_kw,
        total_panels=project.total_panels,
        energy_rate=project.energy_rate,
        status=project.status,
        owner_id=owner_id
    )

    db.add(db_project)
    db.commit()
    db.refresh(db_project)

    return db_project


# =========================================================
# ENERGY ALLOCATION
# =========================================================

def create_energy_allocation(
    db: Session,
    generation_id: int,
    subscription_id: int,
    allocated_kwh: float
):

    db_allocation = models.EnergyAllocation(

        generation_id=generation_id,

        subscription_id=subscription_id,

        allocated_kwh=allocated_kwh,

        verification_status="Pending"
    )

    db.add(db_allocation)

    db.commit()

    db.refresh(db_allocation)

    return db_allocation


def get_energy_allocations(
    db: Session
):

    return db.query(
        models.EnergyAllocation
    ).all()


def get_energy_allocation(
    db: Session,
    allocation_id: int
):

    return db.query(
        models.EnergyAllocation
    ).filter(
        models.EnergyAllocation.id == allocation_id
    ).first()
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app import models

router = APIRouter(tags=["Energy Allocation"])


@router.get("/allocation-preview/{generation_id}/{subscription_id}")
def allocation_preview(
    generation_id: int,
    subscription_id: int,
    db: Session = Depends(get_db),
):
    """Validate an allocation and return the maximum amount that can be assigned.

    This endpoint is a read-only preview. The existing POST /energy-allocation
    endpoint remains responsible for creating the allocation and blockchain record.
    """
    generation = db.query(models.EnergyGeneration).filter(
        models.EnergyGeneration.id == generation_id
    ).first()
    if generation is None:
        raise HTTPException(status_code=404, detail="Energy generation record not found")

    subscription = db.query(models.Subscription).filter(
        models.Subscription.id == subscription_id
    ).first()
    if subscription is None:
        raise HTTPException(status_code=404, detail="Subscription not found")

    if subscription.status != "Active":
        raise HTTPException(status_code=400, detail="Subscription is not active")

    if subscription.project_id != generation.project_id:
        raise HTTPException(
            status_code=400,
            detail="Subscription and generation must belong to the same solar project",
        )

    plan = db.query(models.SubscriptionPlan).filter(
        models.SubscriptionPlan.plan_id == subscription.plan_id
    ).first()
    if plan is None:
        raise HTTPException(status_code=404, detail="Subscription plan not found")

    duplicate = db.query(models.EnergyAllocation).filter(
        models.EnergyAllocation.generation_id == generation_id,
        models.EnergyAllocation.subscription_id == subscription_id,
    ).first()
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail="This subscription has already received an allocation from this generation record",
        )

    allocated = db.query(func.coalesce(func.sum(models.EnergyAllocation.allocated_kwh), 0.0)).filter(
        models.EnergyAllocation.generation_id == generation_id
    ).scalar()

    total_generated = float(generation.energy_kwh or 0)
    already_allocated = float(allocated or 0)
    remaining = max(total_generated - already_allocated, 0.0)
    plan_share = float(plan.energy_share or 0)
    suggested = min(plan_share, remaining)

    if suggested <= 0:
        raise HTTPException(status_code=400, detail="No energy is available for this allocation")

    return {
        "generation_id": generation.id,
        "subscription_id": subscription.id,
        "project_id": generation.project_id,
        "project_name": generation.project.project_name if generation.project else None,
        "generated_kwh": round(total_generated, 3),
        "already_allocated_kwh": round(already_allocated, 3),
        "remaining_kwh": round(remaining, 3),
        "plan_name": plan.plan_name,
        "plan_share_kwh": round(plan_share, 3),
        "suggested_allocation_kwh": round(suggested, 3),
        "will_be_partially_fulfilled": suggested < plan_share,
        "subscription_status": subscription.status,
    }

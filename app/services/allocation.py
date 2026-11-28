from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app import models


def allocate(generated_kwh, subs):
    """
    subs: [{"id": 1, "share_kw": Decimal, "remaining": Decimal}, ...]
    Returns ({subscription_id: kwh}, unallocated_kwh)
    """
    got = {s["id"]: Decimal(0) for s in subs}
    pool = Decimal(generated_kwh)
    active = [s for s in subs if s["remaining"] > 0]

    while pool > Decimal("0.001") and active:
        total_kw = sum(s["share_kw"] for s in active)
        spent = Decimal(0)
        capped = []

        for s in active:
            offer = pool * s["share_kw"] / total_kw
            take = min(offer, s["remaining"] - got[s["id"]])
            got[s["id"]] += take
            spent += take
            if got[s["id"]] >= s["remaining"]:
                capped.append(s)

        pool -= spent

        if not capped:
            break

        active = [s for s in active if s not in capped]

    return got, pool


def month_start():
    now = datetime.utcnow()
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def allocate_generation(db: Session, generation: models.EnergyGeneration):
    start = month_start()

    subscriptions = db.query(models.Subscription).filter(
        models.Subscription.project_id == generation.project_id,
        models.Subscription.status == "Active"
    ).all()

    inputs = []

    for sub in subscriptions:
        paid = db.query(models.Payment).filter(
            models.Payment.subscription_id == sub.id,
            models.Payment.payment_status == "Paid",
            models.Payment.created_at >= start
        ).first()

        if not paid:
            continue

        used = sum(
            a.allocated_kwh
            for a in db.query(models.EnergyAllocation).filter(
                models.EnergyAllocation.subscription_id == sub.id,
                models.EnergyAllocation.allocated_at >= start
            )
        )

        inputs.append({
            "id": sub.id,
            "share_kw": Decimal(str(sub.plan.share_kw)),
            "remaining": Decimal(str(sub.plan.energy_share)) - Decimal(str(used)),
        })

    result, leftover = allocate(Decimal(str(generation.energy_kwh)), inputs)

    for sub_id, kwh in result.items():
        if kwh > 0:
            db.add(models.EnergyAllocation(
                generation_id=generation.id,
                subscription_id=sub_id,
                allocated_kwh=float(round(kwh, 3)),
                verification_status="Pending"
            ))

    generation.unallocated_kwh = float(round(leftover, 3))
    db.commit()
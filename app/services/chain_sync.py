from app.database import SessionLocal
from app import models
from app.blockchain import record_energy_allocation


def submit_pending(generation_id: int):
    """Runs in the background so the API does not wait for the blockchain."""
    db = SessionLocal()
    try:
        rows = db.query(models.EnergyAllocation).filter(
            models.EnergyAllocation.generation_id == generation_id,
            models.EnergyAllocation.verification_status == "Pending"
        ).all()

        for a in rows:
            try:
                result = record_energy_allocation(
                    a.id,
                    a.generation_id,
                    a.subscription_id,
                    a.allocated_kwh
                )
                a.blockchain_hash = result["transaction_hash"]
                a.verification_status = "Verified" if result["status"] == 1 else "Failed"
            except Exception:
                a.verification_status = "Failed"
            db.commit()
    finally:
        db.close()
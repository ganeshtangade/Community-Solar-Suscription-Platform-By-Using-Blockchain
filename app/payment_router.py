import os
from datetime import datetime

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.payment import create_checkout_session
from app.security import get_current_user

router = APIRouter(prefix="/payment", tags=["Payment"])


def month_start():
    now = datetime.utcnow()
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


@router.post("/create-checkout-session/{subscription_id}")
def create_payment(
    subscription_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    subscription = db.get(models.Subscription, subscription_id)

    if not subscription:
        raise HTTPException(status_code=404, detail="Subscription not found")

    if subscription.user_id != user.id:
        raise HTTPException(status_code=403, detail="This is not your subscription")

    if subscription.status != "Active":
        raise HTTPException(status_code=400, detail="Subscription is not active")

    plan = db.get(models.SubscriptionPlan, subscription.plan_id)

    if not plan:
        raise HTTPException(status_code=404, detail="Subscription plan not found")

    already_paid = db.query(models.Payment).filter(
        models.Payment.subscription_id == subscription_id,
        models.Payment.payment_status == "Paid",
        models.Payment.created_at >= month_start()
    ).first()

    if already_paid:
        raise HTTPException(status_code=400, detail="This month is already paid")

    try:
        session = create_checkout_session(
            amount=plan.monthly_fee,
            subscription_id=subscription_id
        )

        payment = models.Payment(
            subscription_id=subscription_id,
            amount=plan.monthly_fee,
            currency="INR",
            stripe_session_id=session.id,
            payment_status="Pending"
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Payment creation failed: {e}")

    return {
        "message": "Checkout session created successfully",
        "payment_id": payment.id,
        "subscription_id": subscription_id,
        "amount": plan.monthly_fee,
        "currency": "INR",
        "payment_status": payment.payment_status,
        "checkout_url": session.url,
        "session_id": session.id
    }


@router.post("/verify/{session_id}")
def verify_payment(
    session_id: str,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    payment = db.query(models.Payment).filter(
        models.Payment.stripe_session_id == session_id
    ).first()

    if not payment:
        raise HTTPException(status_code=404, detail="Payment record not found")

    if payment.subscription.user_id != user.id:
        raise HTTPException(status_code=403, detail="This is not your payment")

    try:
        session = stripe.checkout.Session.retrieve(session_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Payment verification failed: {e}")

    if session.payment_status == "paid":
        payment.payment_status = "Paid"
        db.commit()
        return {
            "message": "Payment verified successfully",
            "payment_id": payment.id,
            "payment_status": payment.payment_status
        }

    return {
        "message": "Payment has not been completed",
        "payment_id": payment.id,
        "payment_status": payment.payment_status
    }


@router.post("/webhook")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    """Stripe calls this itself. It is the safest way to mark payments as Paid."""
    payload = await request.body()
    signature = request.headers.get("stripe-signature")

    try:
        event = stripe.Webhook.construct_event(
            payload, signature, os.getenv("STRIPE_WEBHOOK_SECRET")
        )
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid signature")

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        payment = db.query(models.Payment).filter(
            models.Payment.stripe_session_id == session["id"]
        ).first()

        if payment and session["payment_status"] == "paid":
            payment.payment_status = "Paid"
            db.commit()

    return {"received": True}
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID
import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.config import settings
from app.database import get_db
from app.models import MarketplaceListing, Order, User
from app.policy import total_paise
from app.security import get_current_user, require_role

router = APIRouter(prefix="/api/orders", tags=["Orders"])


class Checkout(BaseModel):
    model_config = ConfigDict(extra="forbid")
    listing_id: int = Field(gt=0)
    quantity: int = Field(strict=True, ge=1, le=1000)
    payment_method: Literal["cash", "card"]
    request_id: UUID


def card_enabled():
    return bool(settings.stripe_secret_key.get_secret_value() and settings.stripe_webhook_secret.get_secret_value())


def summary(order):
    return {k: getattr(order, k) for k in ("id", "listing_id", "quantity", "total_paise", "status", "payment_method")}


@router.get("/methods")
def methods():
    return ["cash", "card"] if card_enabled() else ["cash"]


def apply_session(db, order, session):
    if (session.get("id") != order.checkout_id or session.get("client_reference_id") != str(order.id)
            or session.get("amount_total") != order.total_paise or session.get("currency") != "inr"):
        raise HTTPException(409, "Checkout details do not match the order")
    status = "paid" if session.get("payment_status") == "paid" else (
        "expired" if session.get("status") == "expired" else None)
    if status:
        db.query(Order).filter_by(id=order.id, status="pending").update({"status": status})
        db.commit()
        db.refresh(order)


def checkout_session(db, order):
    key = settings.stripe_secret_key.get_secret_value()
    if not card_enabled():
        raise HTTPException(503, "Card checkout unavailable")
    try:
        if order.checkout_id:
            session = stripe.checkout.Session.retrieve(order.checkout_id, api_key=key)
        else:
            if datetime.utcnow() - order.created_at > timedelta(hours=23):
                raise HTTPException(409, "Checkout needs payment support review")
            origin = settings.frontend_origin.rstrip("/")
            session = stripe.checkout.Session.create(
                api_key=key, idempotency_key=f"helpmate-{order.request_id}-{order.buyer_id}",
                mode="payment", payment_method_types=["card"], client_reference_id=str(order.id),
                success_url=f"{origin}/orders", cancel_url=f"{origin}/orders",
                line_items=[{"quantity": order.quantity, "price_data": {
                    "currency": "inr", "unit_amount": order.total_paise // order.quantity,
                    "product_data": {"name": f"Marketplace listing #{order.listing_id}"}}}])
            order.checkout_id = session.id
            db.commit()
        apply_session(db, order, session)
        return {**summary(order), "checkout_url": session.get("url") if order.status == "pending" else None}
    except stripe.StripeError:
        raise HTTPException(503, "Card checkout unavailable. Resume this order from My orders.")


@router.get("")
def history(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return [summary(o) for o in db.query(Order).filter_by(buyer_id=user.id).order_by(Order.id.desc()).limit(100)]


@router.get("/sales")
def sales(db: Session = Depends(get_db), seller: User = Depends(require_role("farmer"))):
    rows = db.query(Order, MarketplaceListing, User).join(
        MarketplaceListing, Order.listing_id == MarketplaceListing.id).join(
        User, Order.buyer_id == User.id).filter(MarketplaceListing.seller_id == seller.id).order_by(Order.id.desc()).limit(100)
    return [{**summary(order), "title": listing.title, "buyer": buyer.name}
            for order, listing, buyer in rows]


@router.post("")
def create(data: Checkout, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    identity = {"buyer_id": user.id, "request_id": str(data.request_id)}
    order = db.query(Order).filter_by(**identity).first()
    if not order:
        listing = db.query(MarketplaceListing).join(User).filter(MarketplaceListing.id == data.listing_id,
                    User.role == "farmer").with_for_update(of=MarketplaceListing).first()
        if not listing or listing.seller_id == user.id:
            raise HTTPException(400, "Choose a listing from another seller")
        if data.payment_method == "card" and not card_enabled():
            raise HTTPException(400, "Card checkout is unavailable")
        try:
            amount = total_paise(listing.price, data.quantity)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        order = Order(**identity, listing_id=listing.id, quantity=data.quantity, total_paise=amount,
                      payment_method=data.payment_method, status="cash_due" if data.payment_method == "cash" else "pending")
        db.add(order)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            order = db.query(Order).filter_by(**identity).one()
    if (order.listing_id, order.quantity, order.payment_method) != (data.listing_id, data.quantity, data.payment_method):
        raise HTTPException(409, "Request ID already used for another order")
    if order.payment_method == "card" and order.status == "pending":
        return checkout_session(db, order)
    return summary(order)


@router.post("/{order_id}/resume")
def resume(order_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    order = db.query(Order).filter_by(id=order_id, buyer_id=user.id).first()
    if not order:
        raise HTTPException(404, "Order not found")
    return checkout_session(db, order) if order.status == "pending" else summary(order)


@router.post("/webhook")
async def webhook(request: Request, db: Session = Depends(get_db)):
    if not card_enabled():
        raise HTTPException(503, "Card payments disabled")
    try:
        event = stripe.Webhook.construct_event(await request.body(), request.headers.get("stripe-signature", ""),
                                              settings.stripe_webhook_secret.get_secret_value())
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(400, "Invalid webhook")
    if event.type in ("checkout.session.completed", "checkout.session.expired"):
        session = event.data.object
        hire_id=(session.get("metadata") or {}).get("hire_id")
        if hire_id:
            from app.models import HireAgreement
            from app.routers.hires import record_session
            h=db.query(HireAgreement).filter_by(id=hire_id).with_for_update().first()
            if not h: raise HTTPException(409,"Unknown hire reference")
            record_session(db,h,session)
            return {"received":True}
        order = db.query(Order).filter_by(checkout_id=session.id).first()
        if not order:
            # A delivery can race the API transaction. Ask the provider to retry.
            raise HTTPException(503, "Checkout has not been recorded")
        apply_session(db, order, session)
    return {"received": True}


@router.post("/{order_id}/cash-received")
def receive_cash(order_id: int, db: Session = Depends(get_db), admin=Depends(require_role("admin"))):
    changed = db.query(Order).filter_by(id=order_id, payment_method="cash", status="cash_due").update({"status": "paid"})
    db.commit()
    if not changed:
        raise HTTPException(409, "Order has no outstanding cash payment")
    return {"status": "paid"}

"""Regression checks use an isolated database and never contact a payment provider."""
import hashlib
import hmac
import json
import os
import secrets
import tempfile
import time
import unittest
from datetime import date
from unittest.mock import patch
from uuid import uuid4
from pathlib import Path

work = tempfile.TemporaryDirectory()
os.environ.update(SECRET_KEY=secrets.token_hex(32), DATABASE_URL=f"sqlite:///{work.name}/test.db",
                  DEVICE_BINDINGS="{}", STRIPE_SECRET_KEY="", STRIPE_WEBHOOK_SECRET="")
import stripe
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text
from app.database import engine, SessionLocal
from app.migrate import migrate
from app.main import app
from app.models import User, Order
from app.security import hasher
from app.policy import eligible
from app.core.config import settings, DeviceBinding


class Flows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        migrate()
        migrate()
        cls.client = TestClient(app)

    def signup(self, role):
        body = dict(name="Test account", email=f"{uuid4().hex}@example.com", password="example test password",
                    birth_date="1990-01-01", role=role)
        res = self.client.post("/api/auth/register", json=body)
        self.assertEqual(res.status_code, 201, res.text)
        return body, {"Authorization": "Bearer " + res.json()["access_token"]}

    def listing(self):
        _, farmer = self.signup("farmer")
        r = self.client.post("/api/marketplace",headers=farmer,json=dict(title="Rice", description="Local",
                             category="Grain", price="25.55", location="Nabha"))
        self.assertEqual(r.status_code,200,r.text)
        return r.json()["id"],farmer

    def test_age_and_identity(self):
        self.assertTrue(eligible(date(2011,6,4), date(2026,6,4)))
        self.assertFalse(eligible(date(2011,6,5), date(2026,6,4)))
        self.assertFalse(eligible(date(2012,2,29), date(2027,2,28)))
        body, headers = self.signup("worker")
        for change in (dict(birth_date="2099-01-01"),dict(role="admin"),dict(birth_date=None)):
            self.assertEqual(self.client.post("/api/auth/register",json={**body,**change}).status_code,422)
        self.assertEqual(self.client.get("/api/admin/overview",headers=headers).status_code,403)
        self.assertEqual(self.client.post("/api/auth/logout",headers=headers).status_code,204)
        self.assertEqual(self.client.get("/api/auth/me",headers=headers).status_code,401)
        cred = {"email": body["email"].upper(), "password": body["password"]}
        self.assertEqual(self.client.post("/api/auth/login",json=cred).status_code,200)
        # Simulate an existing mixed-case account without an age declaration.
        with engine.begin() as conn:
            conn.execute(text("UPDATE users SET birth_date=NULL, email=upper(email) WHERE email=:email"),{"email":body["email"]})
        self.assertEqual(self.client.post("/api/auth/login",json=cred).status_code,428)
        self.assertEqual(self.client.post("/api/auth/login",json={**cred,"birth_date":"2099-01-01"}).status_code,403)
        self.assertEqual(self.client.post("/api/auth/login",json={**cred,"birth_date":"1990-01-01"}).status_code,200)

    def test_hiring(self):
        _, owner=self.signup("customer")
        _, other=self.signup("customer")
        _, worker=self.signup("worker")
        self.assertEqual(self.client.get("/api/workers").status_code,401)
        profile=dict(skills="Cook, maid",preferred_location="Nabha")
        self.assertEqual(self.client.put("/api/workers/me",json=profile,headers=worker).status_code,200)
        self.assertTrue(self.client.get("/api/workers",headers=owner).json())
        job=dict(title="Cook",category="Cooking",description="Prepare lunch",location="Nabha")
        self.assertEqual(self.client.post("/api/jobs",headers=worker,json=job).status_code,403)
        job_id=self.client.post("/api/jobs",headers=owner,json=job).json()["id"]
        path=f"/api/jobs/{job_id}/apply"
        self.assertEqual(self.client.post(path,headers=owner,json={}).status_code,403)
        app_id=self.client.post(path,headers=worker,json={"duration":"1 day","total_paise":10000}).json()["application_id"]
        self.assertEqual(self.client.post(path,headers=worker,json={}).status_code,409)
        decide=f"/api/jobs/applications/{app_id}/accepted"
        self.assertEqual(self.client.post(decide,headers=other,json={"revision":1}).status_code,404)
        self.assertEqual(self.client.post(decide,headers=owner,json={"revision":1}).status_code,200)
        self.assertEqual(self.client.get("/api/jobs/applications/mine",headers=worker).json()[0]["status"],"accepted")

    def test_orders_and_admin(self):
        listing,seller=self.listing()
        _,buyer=self.signup("customer")
        body=dict(listing_id=listing,quantity=2,payment_method="cash",request_id=str(uuid4()))
        def order(body,auth=buyer): return self.client.post("/api/orders",json=body,headers=auth)
        for change in [dict(quantity=q) for q in (-1,0,1.5,True,1001)]+[dict(total_paise=-1),dict(payment_method="bogus")]:
            self.assertEqual(order({**body,**change}).status_code,422)
        self.assertEqual(order(body,seller).status_code,400)
        self.assertEqual(order({**body,"payment_method":"card"}).status_code,400)
        result=order(body).json()
        self.assertEqual((result["total_paise"],result["status"]),(5110,"cash_due"))
        self.assertEqual(order(body).json()["id"],result["id"])
        self.assertEqual(order({**body,"quantity":3}).status_code,409)
        oid=result["id"]
        self.assertEqual(self.client.post(f"/api/orders/{oid}/resume",headers=seller).status_code,404)
        cash=f"/api/orders/{oid}/cash-received"
        self.assertEqual(self.client.post(cash,headers=buyer).status_code,403)
        with SessionLocal() as db:
            db.add(User(name="Operator",email="ops@example.com",role="admin",birth_date=date(1990,1,1),
                        hashed_password=hasher.hash("operator test password")));db.commit()
        token=self.client.post("/api/auth/login",json=dict(email="ops@example.com",password="operator test password")).json()["access_token"]
        admin={"Authorization":"Bearer "+token}
        self.assertEqual(self.client.get("/api/admin/overview",headers=admin).status_code,200)
        self.assertEqual(self.client.post(cash,headers=admin).status_code,200)
        self.assertEqual(self.client.post(cash,headers=admin).status_code,409)

    def test_card_confirmation(self):
        listing,_=self.listing()
        _,buyer=self.signup("customer")
        def provider(**kw):
            return stripe.StripeObject.construct_from(dict(id="cs_test_local",client_reference_id=kw["client_reference_id"],
                     amount_total=2555,currency="inr",status="open",payment_status="unpaid",url="https://checkout.stripe.com/local"),None)
        with patch.object(settings,"stripe_secret_key",SecretStr("test")),patch.object(settings,"stripe_webhook_secret",SecretStr("test_hook")),patch.object(stripe.checkout.Session,"create",side_effect=provider):
            r=self.client.post("/api/orders",headers=buyer,json=dict(listing_id=listing,quantity=1,payment_method="card",request_id=str(uuid4())))
            self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(r.json()["status"],"pending")
            obj=dict(id="cs_test_local",object="checkout.session",client_reference_id=str(r.json()["id"]),currency="inr",amount_total=2555,payment_status="paid")
            def deliver(amount,valid=True):
                payload=json.dumps(dict(id="evt_test",object="event",type="checkout.session.completed",data={"object":{**obj,"amount_total":amount}}))
                t=int(time.time())
                sig=hmac.new(b"test_hook",f"{t}.{payload}".encode(),hashlib.sha256).hexdigest() if valid else "bad"
                return self.client.post("/api/orders/webhook",content=payload,headers={"stripe-signature":f"t={t},v1={sig}"})
            self.assertEqual(deliver(2555,False).status_code,400)
            self.assertEqual(deliver(1).status_code,409)
            for _ in range(2): self.assertEqual(deliver(2555).status_code,200)
            self.assertEqual(self.client.get("/api/orders",headers=buyer).json()[0]["status"],"paid")

    def test_throttling(self):
        creds = {"email": "unknown@example.com", "password": "invalid password"}
        for _ in range(15):
            self.assertEqual(self.client.post("/api/auth/login", json=creds).status_code, 401)
        blocked = self.client.post("/api/auth/login", json=creds)
        self.assertEqual(blocked.status_code, 429)
        self.assertGreater(int(blocked.headers["retry-after"]), 0)

    def test_devices(self):
        _,owner=self.signup("farmer")
        _,other=self.signup("farmer")
        farm=self.client.post("/api/farms",headers=owner,json={"name":"Field"}).json()["id"]
        key=secrets.token_hex(32)
        with patch.object(settings,"device_bindings",{"test":DeviceBinding(farm_id=farm,key=key)}):
            cmd={"device_id":"test","command":"PUMP_OFF"}
            self.assertEqual(self.client.post("/api/sensors/commands",headers=other,json=cmd).status_code,404)
            self.assertEqual(self.client.post("/api/sensors/commands",headers=owner,json=cmd).status_code,200)
            self.assertEqual(self.client.get("/api/sensors/devices/test/commands").status_code,401)
            self.assertEqual(self.client.get("/api/sensors/devices/test/commands",headers={"x-device-key":key}).json()["commands"][0]["command"],"PUMP_OFF")

if __name__ == "__main__":
    unittest.main()

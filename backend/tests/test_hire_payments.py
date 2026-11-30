import hashlib
import hmac
import json
import time
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from pydantic import SecretStr
import test_admin_management
from app.core.config import settings
from app.main import app
from app.migrate import migrate


class HirePayments(TestCase):
    account=test_admin_management.AdminManagement.account
    client=TestClient(app)

    def test_negotiation_full_payment_and_introduction(self):
        migrate()
        _,owner=self.account("customer")
        _,other=self.account("customer")
        _,worker=self.account("worker")
        _,admin=self.account("admin")
        for term,percent in [("1 day",10),("7 days",15),("1 month",15),("1 year",15)]:
            job=self.client.post("/api/jobs",headers=owner,json=dict(title="Kitchen help",category="Cooking",
                            description="Meals",location="Nabha",duration=term)).json()
            aid=self.client.post(f"/api/jobs/{job['id']}/apply",headers=worker,json={"total_paise":10000}).json()["application_id"]
            base=f"/api/hires/applications/{aid}"
            self.assertEqual(self.client.get(base+"/thread",headers=other).status_code,404)
            self.assertEqual(self.client.post(base+"/messages",headers=owner,json={"body":"Can you include dinner?"}).status_code,201)
            h=self.client.put(base+"/quote",headers=worker,json=dict(duration=term,total_paise=12505,revision=1)).json()
            expected_fee=(12505*percent+50)//100
            self.assertNotIn("fee_paise",h)
            self.assertNotIn("percent",h)
            self.assertEqual(h["helper_paise"],12505-expected_fee)
            for auth in [worker,owner]:
                public=self.client.get(base+"/thread",headers=auth).json()["agreement"]
                self.assertNotIn("percent",public)
                self.assertNotIn("fee_paise",public)
            self.assertNotIn("helper_paise",public)
            ledger=self.client.get("/api/hires/admin",headers=admin).json()["hires"]
            entry=next(r for r in ledger if r["id"]==h["id"])
            self.assertEqual((entry["percent"],entry["fee_paise"]),(percent,expected_fee))
            accept=f"/api/jobs/applications/{aid}/accepted"
            self.assertEqual(self.client.post(accept,headers=owner,json={"revision":1}).status_code,409)
            self.assertEqual(self.client.post(accept,headers=owner,json={"revision":2}).status_code,200)
            self.assertEqual(self.client.put(base+"/quote",headers=worker,json=dict(duration=term,total_paise=9900,revision=2)).status_code,409)
        self.assertEqual(self.client.get("/api/hires/admin",headers=worker).status_code,403)
        release=f"/api/hires/admin/{h['id']}/introduce"
        self.assertEqual(self.client.post(release,headers=admin).status_code,409)
        pay=f"/api/hires/{h['id']}/checkout"
        self.assertEqual(self.client.post(pay,headers=other).status_code,404)
        obj={}
        def create(**kw):
            self.assertEqual(kw["line_items"][0]["price_data"]["unit_amount"],12505)
            obj.update(id="cs_demo_hire",object="checkout.session",metadata=kw["metadata"],
                       client_reference_id=kw["client_reference_id"],currency="inr",amount_total=12505,
                       status="open",payment_status="unpaid",url="https://checkout.stripe.com/example")
            return obj
        def notify(amount):
            payload=json.dumps(dict(id="evt_hire",object="event",type="checkout.session.completed",
                                    data={"object":{**obj,"status":"complete","payment_status":"paid","amount_total":amount}}))
            ts=int(time.time())
            sig=hmac.new(b"test_hook",f"{ts}.{payload}".encode(),hashlib.sha256).hexdigest()
            return self.client.post("/api/orders/webhook",content=payload,headers={"stripe-signature":f"t={ts},v1={sig}"})
        with patch.object(settings,"stripe_secret_key",SecretStr("test")),patch.object(settings,"stripe_webhook_secret",SecretStr("test_hook")),patch("stripe.checkout.Session.create",side_effect=create) as new,patch("stripe.checkout.Session.retrieve",side_effect=lambda *a,**kw:obj):
            self.assertEqual(self.client.post(pay,headers=owner).json()["status"],"awaiting_payment")
            self.assertEqual(self.client.post(pay,headers=owner).status_code,200)
            self.assertEqual(new.call_count,1)
            self.assertEqual(notify(1).status_code,409)
            self.assertEqual(notify(12505).status_code,200)
            self.assertEqual(notify(12505).status_code,200)
            self.assertEqual(self.client.post(pay,headers=owner).json()["status"],"paid")
        thread=lambda auth:self.client.get(base+"/thread",headers=auth).json()
        self.assertIsNone(thread(worker)["contact"])
        self.assertEqual(self.client.get("/api/hires/admin",headers=admin).json()["earned_paise"],1876)
        self.assertEqual(self.client.post(release,headers=admin).status_code,200)
        self.assertTrue(thread(owner)["contact"]["email"])
        self.assertTrue(thread(worker)["contact"]["email"])

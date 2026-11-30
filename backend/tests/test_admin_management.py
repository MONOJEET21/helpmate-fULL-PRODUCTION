from datetime import date, datetime, timedelta
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4
import test_flows
from fastapi.testclient import TestClient
from app import models as m
from app.database import SessionLocal
from app.main import app
from app.migrate import migrate
from app.security import issue_session
from app.routers import reviews


class AdminManagement(TestCase):
    @classmethod
    def setUpClass(cls):
        migrate()
        cls.client = TestClient(app)

    def account(self, role):
        with SessionLocal() as db:
            u=m.User(name=role,role=role,email=f"{uuid4().hex}@example.com",birth_date=date(1990,1,1),hashed_password="!")
            db.add(u);db.flush()
            token=issue_session(db,u)["access_token"]
            return u.id, {"Authorization":"Bearer "+token}

    def test_removal_permissions_and_history(self):
        aid,admin=self.account("admin")
        wid,worker=self.account("worker")
        _,reviewer=self.account("reviewer")
        _,hirer=self.account("customer")
        sid,seller=self.account("farmer")
        jid=self.client.post("/api/jobs",headers=hirer,json=dict(title="Cook",category="Cooking",description="Lunch",location="Nabha")).json()["id"]
        self.client.post(f"/api/jobs/{jid}/apply",headers=worker,json={}).raise_for_status()
        path=f"/api/admin/jobs/{jid}"
        listing=self.client.get("/api/admin/jobs",headers=admin,params={"q":"Cook"}).json()["items"]
        revision={"created_at":next(j["created_at"] for j in listing if j["id"]==jid)}
        for headers,status in [({},401),(worker,403),(reviewer,403)]:
            self.assertEqual(self.client.get("/api/admin/users",headers=headers).status_code,status)
            self.assertEqual(self.client.delete(path,params=revision,headers=headers).status_code,status)
            self.assertEqual(self.client.delete(f"/api/admin/users/{wid}",headers=headers).status_code,status)
        self.assertEqual(self.client.delete(path,params=revision,headers=admin).status_code,204)
        self.assertEqual(self.client.get("/api/jobs/applications/mine",headers=worker).json(),[])
        self.assertEqual(self.client.delete(f"/api/admin/users/{aid}",headers=admin).status_code,409)
        ticket=str(uuid4())
        with SessionLocal() as db:
            db.add(m.WorkerReview(user_id=wid,ticket=ticket,status="pending",expires_at=datetime.utcnow()+timedelta(hours=1)))
            db.add(m.WorkerPhoto(user_id=wid,jpeg=b"test"))
            db.add(m.WorkerProfile(user_id=wid))
            db.commit()
        product=self.client.post("/api/marketplace",headers=seller,json=dict(title="Rice",description="Local",price=5,category="Grain",location="Nabha")).json()["id"]
        buy=dict(listing_id=product,quantity=1,payment_method="cash",request_id=str(uuid4()))
        order=self.client.post("/api/orders",headers=worker,json=buy).json()["id"]
        with patch.object(reviews,"store_op",return_value=1) as cleanup:
            self.assertEqual(self.client.delete(f"/api/admin/users/{wid}",headers=admin).status_code,204)
            cleanup.assert_called_once_with("delete",reviews.key(ticket))
        self.assertEqual(self.client.get("/api/auth/me",headers=worker).status_code,401)
        self.assertEqual(self.client.delete(f"/api/admin/users/{sid}",headers=admin).status_code,204)
        self.assertEqual(self.client.post("/api/orders",headers=hirer,json=buy).status_code,400)
        self.assertFalse(any(x["id"]==product for x in self.client.get("/api/marketplace").json()))
        with SessionLocal() as db:
            self.assertIsNotNone(db.get(m.Order,order))
            self.assertIsNone(db.get(m.WorkerReview,wid))
            self.assertIsNone(db.get(m.WorkerPhoto,wid))
            self.assertEqual(db.query(m.WorkerProfile).filter_by(user_id=wid).count(),0)
            self.assertIsNone(db.get(m.User,wid).birth_date)

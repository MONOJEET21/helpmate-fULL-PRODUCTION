from datetime import date, timedelta
from unittest import TestCase
import test_admin_management
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models import DriverLicence
from app.migrate import migrate


class DriverListings(TestCase):
    account = test_admin_management.AdminManagement.account
    client = TestClient(app)

    def test_publication_duration_and_licence(self):
        migrate()
        wid, worker = self.account("worker")
        _, customer = self.account("customer")
        _, reviewer = self.account("reviewer")
        job = dict(title="Local driver",category="Driving",description="Day shift",location="Nabha",duration="7 days")
        jid=self.client.post("/api/jobs",json=job,headers=customer).json()["id"]
        self.assertEqual(self.client.get("/api/jobs",params={"location":"Nabha","duration":"7 days"}).json()[0]["id"],jid)
        self.assertEqual(self.client.post("/api/jobs",json={**job,"duration":"-7"},headers=customer).status_code,422)
        profile=dict(category="Driving",skills="Driver",availability=["1 day","7 days"],listed=True)
        def save(p): return self.client.put("/api/workers/me",json=p,headers=worker)
        def directory(): return [r["id"] for r in self.client.get("/api/workers",params={"duration":"7 days"},headers=customer).json()]
        def apply(): return self.client.post(f"/api/jobs/{jid}/apply",json={},headers=worker)
        self.assertEqual(save(profile).status_code,403)
        self.assertEqual(save({**profile,"listed":False}).status_code,200)
        self.assertNotIn(wid,directory())
        self.assertEqual(apply().status_code,403)
        self.assertEqual(self.client.post("/api/driver-licences/me",headers=worker).status_code,201)
        queue=self.client.get("/api/driver-licences/queue",headers=reviewer).json()
        path="/api/driver-licences/queue/"+next(r["reference"] for r in queue if r["user_id"]==wid)
        decision=dict(outcome="approved",checked_original=True,valid_until=(date.today()+timedelta(days=30)).isoformat())
        self.assertEqual(self.client.post(path,json=decision,headers=worker).status_code,403)
        self.assertEqual(self.client.post(path,json={**decision,"checked_original":False},headers=reviewer).status_code,422)
        self.assertEqual(self.client.post(path,json=decision,headers=reviewer).status_code,200)
        self.assertEqual(save(profile).status_code,200)
        self.assertIn(wid,directory())
        aid=apply().json()["application_id"]
        self.assertEqual(save({"listed":False}).status_code,200)
        self.assertNotIn(wid,directory())
        self.assertEqual(save({"listed":True}).status_code,200)
        with SessionLocal() as db:
            db.get(DriverLicence,wid).valid_until=date.today()-timedelta(days=1)
            db.commit()
        self.assertNotIn(wid,directory())
        self.assertEqual(self.client.post(f"/api/jobs/applications/{aid}/accepted",headers=customer).status_code,403)
        self.assertEqual(self.client.post("/api/driver-licences/me",headers=worker).status_code,201)

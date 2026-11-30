import base64
import io
import os
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from datetime import date
from uuid import uuid4
from unittest.mock import patch
from PIL import Image
from redis import Redis
import test_flows
from test_flows import SessionLocal, User, TestClient, app, hasher, migrate
from app.routers import reviews


class TrustFlows(unittest.TestCase):
    signup = test_flows.Flows.signup

    @classmethod
    def setUpClass(cls):
        migrate()
        cls.client = TestClient(app)

    def test_portrait(self):
        worker, headers = self.signup("worker")
        _, customer = self.signup("customer")
        _, other = self.signup("worker")
        with SessionLocal() as db:
            uid=db.query(User).filter_by(email=worker["email"]).one().id
        path=f"/api/workers/{uid}/photo"
        pic=io.BytesIO()
        Image.new("RGB",(80,60)).save(pic,format="PNG")
        self.assertEqual(self.client.put("/api/workers/me/photo",json={"image":"invalid"},headers=headers).status_code,422)
        self.assertEqual(self.client.put("/api/workers/me/photo",json={"image":base64.b64encode(pic.getvalue()).decode()},headers=headers).status_code,204)
        self.assertEqual(self.client.get(path).status_code,401)
        self.assertEqual(self.client.get(path,headers=other).status_code,403)
        self.assertEqual(self.client.get(path,headers=customer).headers["content-type"],"image/jpeg")
        self.assertEqual(self.client.delete("/api/workers/me/photo",headers=headers).status_code,204)
        self.assertEqual(self.client.get(path,headers=customer).status_code,404)

    @unittest.skipUnless(os.environ.get("TEST_REDIS_SERVER") or shutil.which("redis-server"), "Install redis-server for isolated TTL tests")
    def test_verification_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            with socket.socket() as probe:
                probe.bind(("127.0.0.1",0))
                port=probe.getsockname()[1]
            proc=subprocess.Popen([os.environ.get("TEST_REDIS_SERVER") or "redis-server","--port",str(port),"--bind","127.0.0.1",
                                   "--dir",tmp,"--save","","--appendonly","no","--slowlog-log-slower-than","-1"],
                                  stdout=subprocess.DEVNULL)
            try:
                for _ in range(100):
                    try:
                        with socket.create_connection(("127.0.0.1",port), timeout=.2): break
                    except OSError: pass
                    time.sleep(.03)
                cache=Redis(host="127.0.0.1",port=port,decode_responses=True,protocol=2)
                with patch.object(reviews,"evidence_store",return_value=cache):
                    self.check_review(cache)
            finally:
                proc.terminate(); proc.wait(timeout=5)

    def check_review(self,cache):
        body, worker=self.signup("worker")
        _, outsider=self.signup("customer")
        _, other=self.signup("worker")
        email=uuid4().hex+"@example.com"
        password="reviewer test password"
        with SessionLocal() as db:
            db.add(User(name="Reviewer",email=email,role="reviewer",birth_date=date(1990,1,1),hashed_password=hasher.hash(password)));db.commit()
        login=self.client.post("/api/auth/login",json={"email":email,"password":password})
        reviewer={"Authorization":"Bearer "+login.json()["access_token"]}
        data=dict(consent=True,identity_method="alternate_photo_id",history="Kitchen work",experience="Two years")
        for auth in [worker,outsider]:
            self.assertEqual(self.client.get("/api/verification/queue",headers=auth).status_code,403)
        self.assertEqual(self.client.post("/api/verification/me",json={**data,"consent":False},headers=worker).status_code,422)
        self.assertEqual(self.client.post("/api/verification/me",json={**data,"identity_method":"masked_aadhaar_in_person"},headers=worker).status_code,422)
        with SessionLocal() as db:
            minor=db.query(User).filter_by(email=body["email"]).one()
            minor.birth_date=date(date.today().year-16,1,1)
            db.commit()
        self.assertEqual(self.client.post("/api/verification/me",json=data,headers=worker).status_code,403)
        with SessionLocal() as db:
            db.query(User).filter_by(email=body["email"]).one().birth_date=date(1990,1,1)
            db.commit()
        for action in ["withdraw","decline","expire","approve"]:
            r=self.client.post("/api/verification/me",json=data,headers=worker)
            self.assertEqual(r.status_code,201,r.text)
            ticket=r.json()["ticket"]; key=reviews.key(ticket); path="/api/verification/queue/"+ticket
            self.assertTrue(0 < cache.ttl(key) <= 86400)
            self.assertEqual(self.client.get(path,headers=reviewer).json()["history"],data["history"])
            self.assertEqual(self.client.get(path,headers=outsider).status_code,403)
            self.assertEqual(self.client.delete("/api/verification/me/"+ticket,headers=other).status_code,409)
            if action=="withdraw":
                self.assertEqual(self.client.delete("/api/verification/me/"+ticket,headers=worker).status_code,200)
            elif action=="expire":
                cache.pexpire(key,5);time.sleep(.03)
                self.assertEqual(self.client.get("/api/verification/me",headers=worker).json()["status"],"expired")
            else:
                self.assertEqual(self.client.post(path,json={"outcome":"approved"},headers=reviewer).status_code,422)
                choice="approved" if action=="approve" else "declined"
                self.assertEqual(self.client.post(path,json=dict(outcome=choice,identity_checked=True,experience_checked=True),headers=reviewer).status_code,200)
            self.assertFalse(cache.exists(key))
            self.assertEqual(self.client.get(path,headers=reviewer).status_code,410)
        self.assertEqual(self.client.get("/api/verification/me",headers=worker).json()["status"],"approved")

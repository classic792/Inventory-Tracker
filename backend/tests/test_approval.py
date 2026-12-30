from datetime import date

from app.core.security import hash_password
from app.db.models import Batch, User

if __package__:
    from .test_master_data import ApiTestCase
else:
    from test_master_data import ApiTestCase


class ApprovalTests(ApiTestCase):
    def test_protected_resources(self):
        for path in ("dashboard/stats", "batches", "adjustments"):
            self.assertEqual(self.client.get("/api/" + path).status_code, 401)

    def test_staff_write_off(self):
        self.start_api()
        location = self.create("locations", name="Store")["id"]
        item = self.item()["id"]
        with self.sessions.begin() as db:
            manager = db.get(User, 2)
            manager.role.role_name = "Manager"
            manager.role.can_approve_adjustments = True
            manager.supervisor_pin_hash = hash_password("0123")
            db.add(Batch(item_id=item, location_id=location, batch_number="A",
                         expiry_date=date(2020, 1, 1), quantity_received=5, quantity_remaining=5))

        batches = self.client.get("/api/batches", headers=self.headers).json()
        payload = dict(item_id=item, location_id=location, batch_id=batches[0]["id"],
                       adjustment_type="EXPIRED_WRITE_OFF", reason_code="expired",
                       expected_quantity=5, counted_quantity=0)

        def submit(**approval):
            return self.client.post("/api/adjustments", headers=self.headers, json=payload | approval)

        self.assertEqual(submit().status_code, 403)
        self.assertEqual(submit(supervisor_id=2, supervisor_pin="0000").status_code, 401)
        verified = self.client.post("/api/auth/verify-supervisor-pin", headers=self.headers,
                                    json={"supervisor_id": 2, "pin": "0123"})
        self.assertEqual(verified.json(), {"supervisor_id": 2})
        saved = submit(**verified.json(), supervisor_pin="0123")
        self.assertEqual(saved.status_code, 201, saved.text)
        self.assertEqual(saved.json()["approved_by_id"], 2)
        self.assertEqual(saved.json()["performed_by_id"], 1)
        self.assertEqual(saved.json()["quantity_delta"], -5)

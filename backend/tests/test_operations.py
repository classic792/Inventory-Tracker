from datetime import date

from app.db.models import Batch, Notification, User

if __package__:
    from .test_master_data import ApiTestCase
else:
    from test_master_data import ApiTestCase


class OperationsTests(ApiTestCase):
    def test_notification_access_and_independent_states(self):
        self.start_api()
        with self.sessions.begin() as db:
            for key, owner in enumerate([None, 1, 2], 1):
                db.add(Notification(id=key, user_id=owner, alert_type="LOW_STOCK", message="Low"))
        path = "/api/notifications"
        self.assertEqual(self.client.get(path).status_code, 401)
        rows = self.client.get(path, headers=self.headers).json()
        self.assertEqual({r["id"] for r in rows}, {1, 2})
        self.assertEqual(self.client.patch(path + "/3/read", headers=self.headers).status_code, 404)
        self.assertEqual(self.client.patch(path + "/1/resolve", headers=self.headers).status_code, 403)
        read = self.client.patch(path + "/1/read", headers=self.headers).json()
        self.assertTrue(read["is_read"])
        self.assertFalse(read["is_resolved"])
        resolved = self.client.patch(path + "/1/resolve", headers=self.admin_headers).json()
        self.assertTrue(resolved["is_resolved"])
        self.assertTrue(resolved["is_read"])

    def test_blind_count(self):
        self.start_api()
        location = self.create("locations", name="Store")["id"]
        item = self.item()["id"]
        with self.sessions.begin() as db:
            db.get(User, 3).role.can_approve_adjustments = True
            db.add(Batch(id=1, item_id=item, location_id=location, batch_number="Test",
                         expiry_date=date(2099, 1, 1), quantity_received=8, quantity_remaining=8))
        path = "/api/adjustments"
        payload = dict(item_id=item, location_id=location, batch_id=1, adjustment_type="BLIND_CYCLE_COUNT",
                       reason_code="Audit", counted_quantity=6)
        self.assertEqual(self.client.post(path, headers=self.headers, json=payload).status_code, 403)
        stale = self.client.post(path, headers=self.admin_headers, json=payload | {"expected_quantity": 9})
        self.assertEqual(stale.status_code, 409)
        self.assertNotIn("current_quantity", stale.text)
        saved = self.client.post(path, headers=self.admin_headers, json=payload)
        self.assertEqual(saved.status_code, 201)
        self.assertEqual(saved.json()["expected_quantity"], 8)
        self.assertEqual(saved.json()["quantity_delta"], -2)
        with self.sessions() as db:
            self.assertEqual(db.get(Batch, 1).quantity_remaining, 6)

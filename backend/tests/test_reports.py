import csv
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from io import BytesIO, StringIO

from openpyxl import load_workbook

from app.core.security import create_access_token
from app.db.models import (
    Batch, Item, Notification, StockAdjustment, StockTransaction, StockTransactionItem, User,
)

if __package__:
    from .test_master_data import ApiTestCase
else:
    from test_master_data import ApiTestCase


class ReportTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.start_api()
        self.today = date.today()
        self.store = self.create("locations", name="Store")["id"]
        self.depot = self.create("locations", name="Depot")["id"]
        self.water = self.item(unit_cost="0.37", selling_price="0.99", reorder_point=5,
                               safety_stock=2, lead_time_days=3)["id"]
        self.juice = self.item(name="Juice", reorder_point=4)["id"]

    def report(self, name, **params):
        response = self.client.get("/api/reports/" + name, params=params, headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text[:500] if not response.is_success else "")
        return response

    def batch(self, db, name, units, status="AVAILABLE", days=0, **kwargs):
        fields = dict(item_id=self.water, location_id=self.store, quantity_received=units,
                      quantity_remaining=units, batch_number=name, status=status,
                      expiry_date=self.today + timedelta(days=days))
        batch = Batch(**(fields | kwargs))
        db.add(batch)
        db.flush()
        return batch

    def transaction(self, db, ref, units, *, item_id=None, flagged=False, **kwargs):
        values = dict(reference_number=ref, performed_by_id=1, transaction_type="SALE",
                      status="COMPLETED", source_location_id=self.store)
        tx = StockTransaction(**(values | kwargs))
        line = StockTransactionItem(item_id=item_id or self.water, scanned_uom="bottle",
                                    scanned_quantity=units, base_quantity=units, is_outlier_flagged=flagged)
        tx.items.append(line)
        db.add(tx)
        db.flush()
        return line

    def test_dashboard_kpis_and_recent_headers(self):
        empty = self.report("dashboard").json()
        statuses = {"AVAILABLE": 0, "IN_TRANSIT": 0, "QUARANTINED": 0, "EXPIRED": 0}
        self.assertEqual(empty["batch_counts_by_status"], statuses)
        self.assertEqual(empty["recent_transactions"], [])
        self.assertEqual(empty["summary"]["items_below_reorder_point"], 2)
        with self.sessions.begin() as db:
            self.batch(db, "equal", 5)
            self.batch(db, "expired by date", 99, days=-1, item_id=self.juice)
            self.batch(db, "expired by status", 8, "EXPIRED", -1)
            self.batch(db, "quarantine", 7, "QUARANTINED")
            self.batch(db, "transit", 6, "IN_TRANSIT")
            self.batch(db, "empty", 0, "DEPLETED")
            for resolved in (False, False, True):
                db.add(Notification(alert_type="LOW_STOCK", message="low", is_resolved=resolved))
            timestamp = datetime.combine(self.today, time.min)
            for n in range(12):
                line = self.transaction(db, f"S-{n}", 1, created_at=timestamp)
            line.transaction.items.append(StockTransactionItem(item_id=self.juice, scanned_uom="bottle",
                                                                scanned_quantity=1, base_quantity=1))
        result = self.report("dashboard").json()
        self.assertEqual(result["batch_counts_by_status"], dict.fromkeys(statuses, 1) | {"AVAILABLE": 2})
        self.assertEqual(result["summary"]["items_below_reorder_point"], 1)
        self.assertEqual(result["summary"]["unresolved_notifications"], 2)
        self.assertEqual(result["stock_by_status"]["AVAILABLE"], 104)
        self.assertEqual([row["reference_number"] for row in result["recent_transactions"]],
                         [f"S-{n}" for n in range(11, 1, -1)])

    def test_manager_review_changes_daily_demand(self):
        first_day = datetime.combine(self.today - timedelta(days=29), time.min)
        with self.sessions.begin() as db:
            db.get(User, 2).role.role_name = "Inventory Manager"
            regular = self.transaction(db, "ordinary", 60, created_at=first_day).id
            spike = self.transaction(db, "spike", 30, flagged=True).id
            self.transaction(db, "old", 150, created_at=first_day - timedelta(microseconds=1))
            self.transaction(db, "future", 150, created_at=first_day + timedelta(days=30))
            self.transaction(db, "cancelled", 150, status="CANCELLED")
            receipt = self.transaction(db, "receipt", 150, flagged=True, transaction_type="RECEIVING").id
            self.batch(db, "sellable", 1)
            self.batch(db, "second location", 2, location_id=self.depot)
            self.batch(db, "expired", 99, days=-1)
            self.batch(db, "quarantined", 99, status="QUARANTINED")

        history = self.report("movements", transaction_type="SALE").json()
        flagged = [row for row in history if row["is_outlier_flagged"]]
        self.assertEqual([row["transaction_item_id"] for row in flagged], [spike])
        self.assertIsNone(flagged[0]["outlier_confirmed_permanent"])
        manager = {"Authorization": "Bearer " + create_access_token(2)}

        def review(line_id, decision, headers=manager):
            return self.client.patch(f"/api/transactions/items/{line_id}/outlier", headers=headers,
                                     json={"outlier_confirmed_permanent": decision})

        self.assertEqual(review(spike, True, {}).status_code, 401)
        self.assertEqual(review(spike, True, self.headers).status_code, 403)
        self.assertEqual(review(spike, None).status_code, 422)
        self.assertEqual(review(999999, True).status_code, 404)
        self.assertEqual(review(regular, True).status_code, 409)
        self.assertEqual(review(receipt, True).status_code, 409)

        for decision, demand, target in [(None, 2, 8), (False, 2, 8), (True, 3, 11),
                                         (True, 3, 11), (False, 2, 8)]:
            with self.subTest(decision=decision):
                if decision is not None:
                    response = review(spike, decision)
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertEqual(response.json()["outlier_confirmed_permanent"], decision)
                water, juice = self.report("replenishment").json()
                self.assertEqual(water["average_daily_demand"], demand)
                self.assertEqual(water["quantity_available"], 3)
                self.assertEqual(water["target_stock"], target)
                self.assertEqual(water["suggested_reorder_quantity"], target - 3)
                self.assertEqual(juice["average_daily_demand"], 0)
                self.assertEqual(juice["suggested_reorder_quantity"], 4)

        with self.sessions.begin() as db:
            self.transaction(db, "one more unit", 1)
            self.batch(db, "over target", 10)
            db.get(Item, self.juice).is_active = False
        forecasts = self.report("replenishment").json()
        self.assertEqual(len(forecasts), 1)
        self.assertEqual(forecasts[0]["target_stock"], 9)
        self.assertEqual(forecasts[0]["suggested_reorder_quantity"], 0)
        self.assertEqual(self.report("dashboard").json()["summary"]["items_below_reorder_point"], 0)

    def exported(self, report_type, fmt, **filters):
        response = self.report("export", report_type=report_type, format=fmt, **filters)
        self.assertTrue(response.headers["content-disposition"].endswith(f'.{fmt}"'))
        if fmt == "csv":
            self.assertIn("text/csv", response.headers["content-type"])
            reader = csv.DictReader(StringIO(response.text))
            return reader.fieldnames, list(reader)
        self.assertIn("spreadsheetml.sheet", response.headers["content-type"])
        workbook = load_workbook(BytesIO(response.content), read_only=True)
        try:
            rows = workbook.active.values
            headers = list(next(rows))
            return headers, [dict(zip(headers, row)) for row in rows]
        finally:
            workbook.close()

    def test_filtered_downloads(self):
        late = datetime.combine(self.today, time(23, 59, 59))
        with self.sessions.begin() as db:
            batch = self.batch(db, "A", 3, received_at=late)
            self.batch(db, "other date", 5, days=31, received_at=late - timedelta(days=1))
            self.batch(db, "last near-expiry day", 1, days=30, received_at=late - timedelta(days=1))
            self.batch(db, "past expiry", 1, days=-1, received_at=late - timedelta(days=1))
            self.batch(db, "other item", 9, item_id=self.juice)
            self.batch(db, "other location", 5, location_id=self.depot)
            self.batch(db, "held", 2, "QUARANTINED")
            self.batch(db, "zero", 0)
            line = self.transaction(db, "matching", 3, created_at=late, source_location_id=self.depot,
                                    destination_location_id=self.store)
            line.transaction.items.append(StockTransactionItem(item_id=self.juice, scanned_uom="bottle",
                                                                scanned_quantity=1, base_quantity=1))
            self.transaction(db, "other type", 2, transaction_type="RECEIVING")
            self.transaction(db, "other day", 2, created_at=late + timedelta(days=1))
            for kind in ("DAMAGED", "THEFT_SHRINKAGE"):
                db.add(StockAdjustment(item_id=self.water, batch_id=batch.id, location_id=self.store,
                                       adjustment_type=kind, reason_code="count", expected_quantity=5,
                                       counted_quantity=2, quantity_delta=-3, notes="=literal note",
                                       performed_by_id=1, approved_by_id=3, created_at=late))

        common = dict(start_date=self.today, end_date=self.today, item_id=self.water, location_id=self.store)
        reports = [
            ("expiry_status", {"status": "AVAILABLE"}, "batch_number", "A"),
            ("stock_valuation", {"status": "AVAILABLE"}, "batch_number", "A"),
            ("movements", {"transaction_type": "SALE"}, "reference_number", "matching"),
            ("adjustments", {"adjustment_type": "THEFT_SHRINKAGE"}, "adjustment_type", "THEFT_SHRINKAGE"),
        ]
        for kind, filters, key, expected in reports:
            for fmt in ("csv", "xlsx"):
                with self.subTest(report=kind, format=fmt):
                    headers, rows = self.exported(kind, fmt, **common, **filters)
                    self.assertEqual([row[key] for row in rows], [expected])
                    if kind == "expiry_status":
                        self.assertEqual(rows[0]["expiry_band"], "EXPIRING_SOON")
                        if fmt == "xlsx":
                            self.assertIsInstance(rows[0]["expiry_date"], datetime)
                    if kind == "stock_valuation":
                        self.assertEqual(Decimal(str(rows[0]["stock_value"])), Decimal("1.11"))
                        self.assertEqual(Decimal(str(rows[0]["selling_value"])), Decimal("2.97"))
                        if fmt == "xlsx":
                            self.assertIsInstance(rows[0]["stock_value"], float)
                    if kind == "adjustments":
                        self.assertEqual(int(rows[0]["quantity_delta"]), -3)
                        self.assertEqual(rows[0]["notes"], "=literal note" if fmt == "xlsx" else "'=literal note")
                    empty_headers, empty = self.exported(kind, fmt, **(common | {"item_id": 99999}), **filters)
                    self.assertEqual(empty_headers, headers)
                    self.assertEqual(empty, [])
        legacy = self.report("export", report_type="inventory")
        self.assertIn("stock_value", next(csv.reader(StringIO(legacy.text))))
        _, expiry_rows = self.exported("expiry_status", "csv", item_id=self.water,
                                       location_id=self.store, status="AVAILABLE")
        self.assertEqual({row["batch_number"]: row["expiry_band"] for row in expiry_rows}, {
            "A": "EXPIRING_SOON", "last near-expiry day": "EXPIRING_SOON",
            "past expiry": "EXPIRED", "other date": "CURRENT",
        })
        for path in ("dashboard", "replenishment", "export?report_type=movements"):
            self.assertEqual(self.client.get("/api/reports/" + path).status_code, 401)
        invalid = self.client.get("/api/reports/export", headers=self.headers,
                                  params=dict(report_type="expiry_status", start_date="2026-02-01",
                                              end_date="2026-01-31"))
        self.assertEqual(invalid.status_code, 400)

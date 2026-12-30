from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

from PIL import Image

from app.db.models import Batch, Notification, StockTransaction, StockTransactionItem
from app.services.file_storage import MAX_SIZE, PHOTO_DIR
if __package__:
    from .test_master_data import ApiTestCase
else:
    from test_master_data import ApiTestCase


class TransactionTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.start_api()
        self.source = self.create("locations", name="Store")["id"]
        self.dest = self.create("locations", name="Branch")["id"]
        self.scan = dict(item_id=self.item(pack_uom="box", pack_conversion_factor=12)["id"],
                         scanned_uom="bottle", scanned_quantity=1)
        self.lot = dict(self.scan, batch_number="LOT-A", expiry_date="2099-01-01")

    def receive(self, **kwargs):
        return self.create("transactions", transaction_type="RECEIVING",
                           destination_location_id=self.source, items=[self.lot | kwargs])

    def post(self, kind, *lines, **fields):
        return self.client.post("/api/transactions", headers=self.headers,
                                json=dict(transaction_type=kind, items=list(lines), **fields))

    def upload(self, data, mime):
        response = self.client.post("/api/uploads/batch-photo", headers=self.headers,
                                    files={"file": ("photo", data, mime)})
        if response.status_code == 201:
            path = PHOTO_DIR / response.json()["photo_url"].split("/")[-1]
            self.addCleanup(path.unlink, missing_ok=True)
        return response

    def test_upload_and_receive(self):
        urls = set()
        for fmt in ["JPEG", "PNG", "WEBP", "JPEG"]:
            buffer = BytesIO()
            Image.new("RGB", (5, 5)).save(buffer, fmt)
            data = buffer.getvalue()
            response = self.upload(data, "image/" + fmt.lower())
            self.assertEqual(response.status_code, 201, response.text)
            url = response.json()["photo_url"]
            self.assertEqual(self.client.get(url).status_code, 401)
            photo = self.client.get(url, headers=self.headers)
            self.assertEqual(photo.content, data)
            self.assertIn("no-store", photo.headers["cache-control"])
            urls.add(url)
        self.assertEqual(len(urls), 4)
        result = self.receive(date_photo_url=url, scanned_uom="box", expected_quantity=10,
                              manufacturing_date="2025-10-24")
        self.assertEqual(self.client.get("/api/batches", headers=self.headers).json()[0]["date_photo_url"], url)
        self.assertEqual(result["status"], "FLAGGED_MISMATCH")
        self.assertEqual(result["items"][0]["base_quantity"], 12)
        self.assertEqual(self.receive()["status"], "COMPLETED")
        with self.sessions() as db:
            batch = db.query(Batch).one()
            self.assertEqual(batch.date_photo_url, url)
            self.assertEqual(batch.manufacturing_date.isoformat(), "2025-10-24")
            self.assertEqual(batch.expiry_date.isoformat(), self.lot["expiry_date"])
            self.assertEqual(batch.quantity_remaining, 13)
            self.assertEqual(db.query(Notification).one().alert_type, "DOCK_MISMATCH")

    def test_receipt_date_review(self):
        route = dict(destination_location_id=self.source)
        self.receive()
        self.receive(manufacturing_date="2024-04-03")
        for date, status in [("2025-10-01", 409), ("2099-12-31", 422)]:
            line = dict(self.lot, manufacturing_date=date)
            self.assertEqual(self.post("RECEIVING", line, **route).status_code, status)
        missing = dict(self.lot, date_photo_url="/uploads/batch-dates/" + "0" * 36 + ".jpg")
        self.assertEqual(self.post("RECEIVING", missing, **route).status_code, 404)
        with self.sessions() as db:
            batch = db.query(Batch).one()
            self.assertEqual(batch.manufacturing_date.isoformat(), "2024-04-03")
            self.assertEqual(batch.quantity_remaining, 2)

    def test_invalid_uploads(self):
        for mime in ("application/pdf", "application/octet-stream", "image/jpeg"):
            self.assertEqual(self.upload(b"bad", mime).status_code, 400)
        self.assertEqual(self.upload(bytes(MAX_SIZE + 1), "image/png").status_code, 413)
        self.assertEqual(self.client.post("/api/transactions", json={}).status_code, 401)

    def test_receive_from_supplier(self):
        supplier_id = self.create("suppliers", name="Depot")["id"]
        receipt = dict(destination_location_id=self.source)
        retired = self.post("RECEIVING", self.lot, **receipt, supplier_donor_id=supplier_id)
        self.assertEqual(retired.status_code, 422)
        response = self.post("RECEIVING", self.lot, **receipt, supplier_id=supplier_id)
        self.assertEqual(response.status_code, 201, response.text)
        with self.sessions() as db:
            self.assertEqual(db.query(StockTransaction).one().supplier_id, supplier_id)
            self.assertEqual(db.query(Batch).one().supplier_id, supplier_id)

    def test_batch_listing_and_first_expiry_order(self):
        first = self.receive()["items"][0]["batch_id"]
        tied = self.receive(batch_number="LOT-B")["items"][0]["batch_id"]
        earliest = self.receive(batch_number="LOT-C", expiry_date="2098-01-01")["items"][0]["batch_id"]
        for path in ("/api/batches", f"/api/batches/fefo/{self.scan['item_id']}"):
            with self.subTest(path=path):
                response = self.client.get(path, headers=self.headers)
                self.assertEqual(response.status_code, 200, response.text)
                rows = response.json()
                self.assertEqual([row["id"] for row in rows], [earliest, first, tied])
                for row in rows:
                    self.assertIsNone(row["date_photo_url"])
                    self.assertEqual(row["location"], {"id": self.source, "name": "Store"})
                    self.assertEqual(row["base_uom"], "bottle")

    def test_invalid_receipt_rolls_back_stock_and_alert(self):
        for invalid in (dict(scanned_uom="unknown"), dict(scanned_quantity=0)):
            response = self.post("RECEIVING", self.lot | invalid, destination_location_id=self.source)
            self.assertEqual(response.status_code, 422)
        response = self.post("RECEIVING", self.lot | {"expected_quantity": 3},
                             self.lot | {"expiry_date": "2001-01-01"},
                             destination_location_id=self.source)
        self.assertEqual(response.status_code, 409)
        with self.sessions() as db:
            for model in (Batch, Notification, StockTransaction, StockTransactionItem):
                self.assertEqual(db.query(model).count(), 0)

    def test_sales_and_returns(self):
        key = self.receive(scanned_quantity=10)["items"][0]["batch_id"]
        line = dict(self.scan, batch_id=key)
        for qty in [1, 1, 1, 1, 1, 5]:
            sale = self.create("transactions", transaction_type="SALE", source_location_id=self.source,
                               items=[dict(line, scanned_quantity=qty)])
            self.assertEqual(sale["items"][0]["is_outlier_flagged"], qty == 5)
        with self.sessions() as db:
            self.assertEqual(db.get(Batch, key).status, "DEPLETED")
            self.assertEqual(db.query(Notification).one().alert_type, "OUTLIER_SPIKE")
        for kind in ("RETURN_RESELLABLE", "RETURN_QUARANTINE"):
            self.create("transactions", transaction_type=kind, destination_location_id=self.source,
                        items=[line])
        with self.sessions() as db:
            self.assertEqual({b.status: b.quantity_remaining for b in db.query(Batch)},
                             {"AVAILABLE": 1, "QUARANTINED": 1})

    def test_dedicated_dispatch_requires_transfer_confirmation(self):
        batch = self.receive(scanned_quantity=8)["items"][0]["batch_id"]
        dispatch = self.create("transfers", batch_id=batch, quantity=2, destination_location_id=self.dest)
        transfer = self.client.get("/api/transfers", headers=self.headers).json()[0]
        self.assertEqual(transfer["id"], dispatch["transfer_id"])
        result = self.post("TRANSFER_IN", dict(self.scan, batch_id=transfer["batch_id"]),
                           source_location_id=self.source, destination_location_id=self.dest)
        self.assertEqual(result.status_code, 409)

    def test_transfer(self):
        route = dict(source_location_id=self.source, destination_location_id=self.dest)
        key = self.receive(scanned_quantity=8)["items"][0]["batch_id"]
        outbound = self.create("transactions", transaction_type="TRANSFER_OUT", **route,
                               items=[dict(self.scan, batch_id=key, scanned_quantity=6)])
        line = dict(self.scan, batch_id=outbound["items"][0]["batch_id"], scanned_quantity=3)
        for status in ("IN_TRANSIT", "COMPLETED"):
            self.create("transactions", transaction_type="TRANSFER_IN", **route, items=[line])
            with self.sessions() as db:
                self.assertEqual(db.get(StockTransaction, outbound["id"]).status, status)
                self.assertEqual(sum(b.quantity_remaining for b in db.query(Batch)), 8)
        self.assertEqual(self.post("TRANSFER_IN", line, **route).status_code, 409)
        with self.sessions() as db:
            self.assertEqual(db.query(Batch).filter_by(location_id=self.dest).one().quantity_remaining, 6)

    def test_rollback_and_concurrent_sale(self):
        key = self.receive()["items"][0]["batch_id"]
        line = dict(self.scan, batch_id=key)
        self.assertEqual(self.post("SALE", line, line, source_location_id=self.source).status_code, 409)
        with self.sessions() as db:
            self.assertEqual(db.query(StockTransaction).count(), 1)
            self.assertEqual(db.query(StockTransactionItem).count(), 1)
            self.assertIsNone(db.get(Batch, key).date_photo_url)
        with ThreadPoolExecutor(max_workers=2) as pool:
            codes = pool.map(lambda _: self.post("SALE", line, source_location_id=self.source).status_code,
                             range(2))
        self.assertEqual(sorted(codes), [201, 409])

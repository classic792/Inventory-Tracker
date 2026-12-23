
import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# ENUMS

class LocationType(str, enum.Enum):
    STORAGE = "STORAGE"
    SHOP_FLOOR = "SHOP_FLOOR"
    IN_TRANSIT = "IN_TRANSIT"
    QUARANTINE = "QUARANTINE"


class PartyType(str, enum.Enum):
    SUPPLIER = "SUPPLIER"
    DONOR = "DONOR"
    BOTH = "BOTH"


class ABCClass(str, enum.Enum):
    A = "A"
    B = "B"
    C = "C"


class BatchStatus(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    QUARANTINED = "QUARANTINED"
    IN_TRANSIT = "IN_TRANSIT"
    EXPIRED = "EXPIRED"
    DEPLETED = "DEPLETED"


class TransactionType(str, enum.Enum):
    RECEIVING = "RECEIVING"
    SALE = "SALE"
    RETURN_RESELLABLE = "RETURN_RESELLABLE"
    RETURN_QUARANTINE = "RETURN_QUARANTINE"
    TRANSFER_OUT = "TRANSFER_OUT"
    TRANSFER_IN = "TRANSFER_IN"


class TransactionStatus(str, enum.Enum):
    COMPLETED = "COMPLETED"
    IN_TRANSIT = "IN_TRANSIT"
    FLAGGED_MISMATCH = "FLAGGED_MISMATCH"
    CANCELLED = "CANCELLED"


class AdjustmentType(str, enum.Enum):
    DAMAGED = "DAMAGED"
    EXPIRED_WRITE_OFF = "EXPIRED_WRITE_OFF"
    BLIND_CYCLE_COUNT = "BLIND_CYCLE_COUNT"
    THEFT_SHRINKAGE = "THEFT_SHRINKAGE"


class AlertType(str, enum.Enum):
    EXPIRY_30_DAY = "EXPIRY_30_DAY"
    EXPIRY_14_DAY = "EXPIRY_14_DAY"
    LOW_STOCK = "LOW_STOCK"
    OUTLIER_SPIKE = "OUTLIER_SPIKE"
    DOCK_MISMATCH = "DOCK_MISMATCH"
    MICRO_COUNT_TASK = "MICRO_COUNT_TASK"


# MODELS


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    role_name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    can_approve_adjustments: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    can_edit_master_data: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )

    users: Mapped[list["User"]] = relationship(back_populates="role")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False
    )
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    supervisor_pin_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone_number: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )

    role: Mapped["Role"] = relationship(back_populates="users")
    performed_transactions: Mapped[list["StockTransaction"]] = relationship(
        back_populates="performed_by"
    )
    performed_adjustments: Mapped[list["StockAdjustment"]] = relationship(
        foreign_keys="StockAdjustment.performed_by_id", back_populates="performed_by"
    )
    approved_adjustments: Mapped[list["StockAdjustment"]] = relationship(
        foreign_keys="StockAdjustment.approved_by_id", back_populates="approved_by"
    )
    notifications: Mapped[list["Notification"]] = relationship(back_populates="user")


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    items: Mapped[list["Item"]] = relationship(back_populates="category")


class Location(Base):
    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    barcode: Mapped[str | None] = mapped_column(
        String(100), unique=True, nullable=True
    )
    zone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    aisle: Mapped[str | None] = mapped_column(String(50), nullable=True)
    rack: Mapped[str | None] = mapped_column(String(50), nullable=True)
    shelf: Mapped[str | None] = mapped_column(String(50), nullable=True)
    location_type: Mapped[LocationType] = mapped_column(
        Enum(LocationType), nullable=False, default=LocationType.STORAGE
    )
    pick_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    batches: Mapped[list["Batch"]] = relationship(back_populates="location")
    adjustments: Mapped[list["StockAdjustment"]] = relationship(
        back_populates="location"
    )


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    party_type: Mapped[PartyType] = mapped_column(
        Enum(PartyType), nullable=False, default=PartyType.SUPPLIER
    )
    contact_person: Mapped[str | None] = mapped_column(String(120), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    email: Mapped[str | None] = mapped_column(String(120), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)

    batches: Mapped[list["Batch"]] = relationship(back_populates="supplier")
    transactions: Mapped[list["StockTransaction"]] = relationship(
        back_populates="supplier"
    )


class SkuSequence(Base):
    __tablename__ = "sku_sequences"

    prefix: Mapped[str] = mapped_column(String(3), primary_key=True)
    last_number: Mapped[str] = mapped_column(String(79), nullable=False)


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    sku: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    barcode: Mapped[str | None] = mapped_column(
        String(100), index=True, unique=False, nullable=True
    )
    outer_pack_barcode: Mapped[str | None] = mapped_column(
        String(100), index=True, unique=False, nullable=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    base_uom: Mapped[str] = mapped_column(String(30), nullable=False)
    pack_uom: Mapped[str | None] = mapped_column(String(30), nullable=True)
    abc_class: Mapped[ABCClass | None] = mapped_column(
        Enum(ABCClass, name="abcclass")
    )
    pack_conversion_factor: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1
    )
    reorder_point: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    safety_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unit_cost: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00")
    )
    selling_price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00")
    )
    first_expiry_alert_days: Mapped[int] = mapped_column(
        Integer, nullable=False, default=30
    )
    second_expiry_alert_days: Mapped[int] = mapped_column(
        Integer, nullable=False, default=14
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    category: Mapped["Category"] = relationship(back_populates="items")
    batches: Mapped[list["Batch"]] = relationship(back_populates="item")
    transaction_items: Mapped[list["StockTransactionItem"]] = relationship(
        back_populates="item"
    )
    adjustments: Mapped[list["StockAdjustment"]] = relationship(back_populates="item")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="item")


class Batch(Base):
    __tablename__ = "batches"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="RESTRICT"), nullable=False
    )
    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )
    supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    batch_number: Mapped[str] = mapped_column(String(100), nullable=False)
    date_photo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    manufacturing_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    quantity_received: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_remaining: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[BatchStatus] = mapped_column(
        Enum(BatchStatus), nullable=False, default=BatchStatus.AVAILABLE
    )
    first_alert_sent: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    second_alert_sent: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )

    item: Mapped["Item"] = relationship(back_populates="batches")
    location: Mapped["Location"] = relationship(back_populates="batches")
    supplier: Mapped["Supplier | None"] = relationship(back_populates="batches")
    transaction_items: Mapped[list["StockTransactionItem"]] = relationship(
        back_populates="batch"
    )
    adjustments: Mapped[list["StockAdjustment"]] = relationship(back_populates="batch")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="batch")


class StockTransaction(Base):
    __tablename__ = "stock_transactions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    reference_number: Mapped[str] = mapped_column(
        String(80), unique=True, nullable=False
    )
    transaction_type: Mapped[TransactionType] = mapped_column(
        Enum(TransactionType), nullable=False
    )
    status: Mapped[TransactionStatus] = mapped_column(
        Enum(TransactionStatus), nullable=False, default=TransactionStatus.COMPLETED
    )
    supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    source_location_id: Mapped[int | None] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=True
    )
    destination_location_id: Mapped[int | None] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=True
    )
    performed_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    device_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )

    supplier: Mapped["Supplier | None"] = relationship(back_populates="transactions")
    source_location: Mapped["Location | None"] = relationship(
        foreign_keys=[source_location_id]
    )
    destination_location: Mapped["Location | None"] = relationship(
        foreign_keys=[destination_location_id]
    )
    performed_by: Mapped["User"] = relationship(back_populates="performed_transactions")
    items: Mapped[list["StockTransactionItem"]] = relationship(
        back_populates="transaction", cascade="all, delete-orphan"
    )
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="transaction"
    )


class StockTransactionItem(Base):
    __tablename__ = "stock_transaction_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    transaction_id: Mapped[int] = mapped_column(
        ForeignKey("stock_transactions.id", ondelete="CASCADE"), nullable=False
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="RESTRICT"), nullable=False
    )
    batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("batches.id", ondelete="RESTRICT"), nullable=True
    )
    scanned_uom: Mapped[str] = mapped_column(String(30), nullable=False)
    scanned_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    base_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    is_outlier_flagged: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    outlier_confirmed_permanent: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True
    )

    transaction: Mapped["StockTransaction"] = relationship(back_populates="items")
    item: Mapped["Item"] = relationship(back_populates="transaction_items")
    batch: Mapped["Batch | None"] = relationship(back_populates="transaction_items")


class StockAdjustment(Base):
    __tablename__ = "stock_adjustments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="RESTRICT"), nullable=False
    )
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("batches.id", ondelete="RESTRICT"), nullable=False
    )
    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )
    adjustment_type: Mapped[AdjustmentType] = mapped_column(
        Enum(AdjustmentType), nullable=False
    )
    reason_code: Mapped[str] = mapped_column(String(80), nullable=False)
    expected_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    counted_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    evidence_photo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    performed_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    approved_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )

    item: Mapped["Item"] = relationship(back_populates="adjustments")
    batch: Mapped["Batch"] = relationship(back_populates="adjustments")
    location: Mapped["Location"] = relationship(back_populates="adjustments")
    performed_by: Mapped["User"] = relationship(
        foreign_keys=[performed_by_id], back_populates="performed_adjustments"
    )
    approved_by: Mapped["User"] = relationship(
        foreign_keys=[approved_by_id], back_populates="approved_adjustments"
    )


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True
    )
    item_id: Mapped[int | None] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), nullable=True
    )
    batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("batches.id", ondelete="CASCADE"), nullable=True
    )
    transaction_id: Mapped[int | None] = mapped_column(
        ForeignKey("stock_transactions.id", ondelete="CASCADE"), nullable=True
    )
    alert_type: Mapped[AlertType] = mapped_column(Enum(AlertType), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )

    user: Mapped["User | None"] = relationship(back_populates="notifications")
    item: Mapped["Item | None"] = relationship(back_populates="notifications")
    batch: Mapped["Batch | None"] = relationship(back_populates="notifications")
    transaction: Mapped["StockTransaction | None"] = relationship(
        back_populates="notifications"
    )
    # REQUEST MANAGEMENT

class RequestStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PARTIALLY_FULFILLED = "PARTIALLY_FULFILLED"
    FULFILLED = "FULFILLED"
    CANCELLED = "CANCELLED"


class StockRequest(Base):
    __tablename__ = "stock_requests"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    reference_number: Mapped[str] = mapped_column(
        String(80), unique=True, nullable=False
    )

    requester_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="RESTRICT"), nullable=False
    )
    source_location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )
    destination_location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False
    )

    requested_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    approved_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fulfilled_quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[RequestStatus] = mapped_column(
        Enum(RequestStatus), nullable=False, default=RequestStatus.PENDING
    )

    approved_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    approval_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )


class StockRequestFulfillment(Base):
    __tablename__ = "stock_request_fulfillments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    request_id: Mapped[int] = mapped_column(
        ForeignKey("stock_requests.id", ondelete="RESTRICT"), nullable=False
    )
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("batches.id", ondelete="RESTRICT"), nullable=False
    )
    transaction_id: Mapped[int] = mapped_column(
        ForeignKey("stock_transactions.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )

    quantity_issued: Mapped[int] = mapped_column(Integer, nullable=False)

    issued_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    received_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )

    received_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )

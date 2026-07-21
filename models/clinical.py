from datetime import datetime
from extensions import db


class LabRequest(db.Model):
    __tablename__ = "lab_requests"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False)
    encounter_id = db.Column(db.Integer, db.ForeignKey("encounters.id"), nullable=False)
    requested_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    assigned_to_id = db.Column(db.Integer, db.ForeignKey("users.id"))

    test_name = db.Column(db.String(120), nullable=False)
    priority = db.Column(db.String(20), default="routine")  # routine, urgent, emergency
    status = db.Column(db.String(20), default="pending")  # pending, in_progress, completed
    result_text = db.Column(db.Text)
    result_file_path = db.Column(db.String(255))

    requested_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)

    patient = db.relationship("Patient")
    requested_by = db.relationship("User", foreign_keys=[requested_by_id])
    assigned_to = db.relationship("User", foreign_keys=[assigned_to_id])


class Prescription(db.Model):
    __tablename__ = "prescriptions"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False)
    encounter_id = db.Column(db.Integer, db.ForeignKey("encounters.id"), nullable=False)
    prescribed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    dispensed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))

    drug_name = db.Column(db.String(120), nullable=False)
    dosage = db.Column(db.String(80))
    frequency = db.Column(db.String(80))
    duration = db.Column(db.String(80))
    quantity = db.Column(db.Integer)
    status = db.Column(db.String(20), default="pending")  # pending, dispensed, out_of_stock

    prescribed_at = db.Column(db.DateTime, default=datetime.utcnow)
    dispensed_at = db.Column(db.DateTime)

    patient = db.relationship("Patient")
    prescribed_by = db.relationship("User", foreign_keys=[prescribed_by_id])
    dispensed_by = db.relationship("User", foreign_keys=[dispensed_by_id])


class InventoryItem(db.Model):
    __tablename__ = "inventory_items"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(50))  # medicine, reagent, consumable, ppe, office
    unit = db.Column(db.String(20))  # tablets, boxes, vials, etc.
    quantity_in_stock = db.Column(db.Integer, default=0)
    reorder_level = db.Column(db.Integer, default=10)
    unit_price = db.Column(db.Float)
    batch_number = db.Column(db.String(50))
    expiry_date = db.Column(db.Date)
    supplier = db.Column(db.String(120))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    @property
    def is_low_stock(self):
        return self.quantity_in_stock <= self.reorder_level

    @property
    def is_expiring_soon(self):
        if not self.expiry_date:
            return False
        return (self.expiry_date - datetime.utcnow().date()).days <= 60


class StockMovement(db.Model):
    __tablename__ = "stock_movements"

    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("inventory_items.id"), nullable=False)
    movement_type = db.Column(db.String(10))  # in, out
    quantity = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(255))
    performed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    item = db.relationship("InventoryItem", backref="movements")
    performed_by = db.relationship("User")

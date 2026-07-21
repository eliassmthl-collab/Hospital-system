from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from extensions import db
from models import Prescription, InventoryItem, StockMovement, log_action
from utils.access import roles_required

bp = Blueprint("pharmacy", __name__, url_prefix="/pharmacy")


@bp.route("/prescriptions")
@login_required
@roles_required("pharmacist", "admin", "super_admin")
def prescription_list():
    status_filter = request.args.get("status", "pending")
    q = Prescription.query
    if status_filter != "all":
        q = q.filter_by(status=status_filter)
    prescriptions = q.order_by(Prescription.prescribed_at.desc()).all()
    return render_template("pharmacy/prescription_list.html", prescriptions=prescriptions,
                            status_filter=status_filter)


@bp.route("/prescriptions/<int:prescription_id>")
@login_required
@roles_required("pharmacist", "doctor", "admin", "super_admin")
def prescription_detail(prescription_id):
    prescription = Prescription.query.get_or_404(prescription_id)
    # Try to match against inventory for availability check
    matching_item = InventoryItem.query.filter(
        InventoryItem.name.ilike(f"%{prescription.drug_name}%"),
        InventoryItem.category == "medicine"
    ).first()
    return render_template("pharmacy/prescription_detail.html", prescription=prescription,
                            matching_item=matching_item)


@bp.route("/prescriptions/<int:prescription_id>/dispense", methods=["POST"])
@login_required
@roles_required("pharmacist", "admin", "super_admin")
def dispense(prescription_id):
    """Dispensing automatically updates inventory."""
    prescription = Prescription.query.get_or_404(prescription_id)
    quantity = request.form.get("quantity_dispensed", type=int) or prescription.quantity or 1
    item_id = request.form.get("item_id", type=int)

    if item_id:
        item = InventoryItem.query.get(item_id)
        if item:
            if item.quantity_in_stock < quantity:
                flash(f"Insufficient stock: only {item.quantity_in_stock} units of {item.name} available.",
                      "danger")
                prescription.status = "out_of_stock"
                db.session.commit()
                return redirect(url_for("pharmacy.prescription_detail", prescription_id=prescription.id))

            item.quantity_in_stock -= quantity
            movement = StockMovement(
                item_id=item.id, movement_type="out", quantity=quantity,
                reason=f"Dispensed for prescription #{prescription.id}",
                performed_by_id=current_user.id,
            )
            db.session.add(movement)

    prescription.status = "dispensed"
    prescription.dispensed_by_id = current_user.id
    prescription.dispensed_at = datetime.utcnow()
    prescription.quantity = quantity
    db.session.commit()

    log_action(current_user, f"Dispensed {prescription.drug_name} (qty {quantity})",
                affected_record=f"Prescription #{prescription.id}")
    flash(f"{prescription.drug_name} dispensed. Inventory updated automatically.", "success")
    return redirect(url_for("pharmacy.prescription_list"))


@bp.route("/prescriptions/<int:prescription_id>/label")
@login_required
@roles_required("pharmacist", "admin", "super_admin")
def print_label(prescription_id):
    prescription = Prescription.query.get_or_404(prescription_id)
    return render_template("pharmacy/print_label.html", prescription=prescription)


@bp.route("/drugs")
@login_required
@roles_required("pharmacist", "admin", "super_admin")
def drug_search():
    query = request.args.get("q", "").strip()
    items_q = InventoryItem.query.filter_by(category="medicine")
    if query:
        items_q = items_q.filter(InventoryItem.name.ilike(f"%{query}%"))
    items = items_q.order_by(InventoryItem.name).all()
    return render_template("pharmacy/drug_search.html", items=items, query=query)

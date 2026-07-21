from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from extensions import db
from models import InventoryItem, StockMovement, log_action
from utils.access import roles_required

bp = Blueprint("inventory", __name__, url_prefix="/inventory")


@bp.route("/items")
@login_required
@roles_required("inventory_officer", "pharmacist", "admin", "super_admin")
def item_list():
    category = request.args.get("category", "all")
    q = InventoryItem.query
    if category != "all":
        q = q.filter_by(category=category)
    items = q.order_by(InventoryItem.name).all()
    return render_template("inventory/item_list.html", items=items, category=category)


@bp.route("/items/new", methods=["GET", "POST"])
@login_required
@roles_required("inventory_officer", "admin", "super_admin")
def create_item():
    if request.method == "POST":
        expiry_raw = request.form.get("expiry_date")
        item = InventoryItem(
            name=request.form.get("name", "").strip(),
            category=request.form.get("category"),
            unit=request.form.get("unit"),
            quantity_in_stock=request.form.get("quantity_in_stock", type=int) or 0,
            reorder_level=request.form.get("reorder_level", type=int) or 10,
            unit_price=request.form.get("unit_price", type=float),
            batch_number=request.form.get("batch_number"),
            expiry_date=datetime.strptime(expiry_raw, "%Y-%m-%d").date() if expiry_raw else None,
            supplier=request.form.get("supplier"),
        )
        db.session.add(item)
        db.session.commit()
        log_action(current_user, f"Added inventory item: {item.name}", affected_record=f"Item #{item.id}")
        flash(f"{item.name} added to inventory.", "success")
        return redirect(url_for("inventory.item_list"))

    return render_template("inventory/create_item.html")


@bp.route("/items/<int:item_id>/stock", methods=["POST"])
@login_required
@roles_required("inventory_officer", "admin", "super_admin")
def adjust_stock(item_id):
    item = InventoryItem.query.get_or_404(item_id)
    movement_type = request.form.get("movement_type")
    quantity = request.form.get("quantity", type=int) or 0
    reason = request.form.get("reason", "")

    if movement_type == "in":
        item.quantity_in_stock += quantity
    elif movement_type == "out":
        if quantity > item.quantity_in_stock:
            flash("Cannot remove more stock than is available.", "danger")
            return redirect(url_for("inventory.item_list"))
        item.quantity_in_stock -= quantity

    movement = StockMovement(
        item_id=item.id, movement_type=movement_type, quantity=quantity,
        reason=reason, performed_by_id=current_user.id,
    )
    db.session.add(movement)
    db.session.commit()
    log_action(current_user, f"Stock {movement_type}: {item.name} (qty {quantity})",
                affected_record=f"Item #{item.id}")
    flash(f"Stock {'added to' if movement_type == 'in' else 'removed from'} {item.name}.", "success")
    return redirect(url_for("inventory.item_list"))


@bp.route("/items/<int:item_id>/history")
@login_required
@roles_required("inventory_officer", "admin", "super_admin")
def item_history(item_id):
    item = InventoryItem.query.get_or_404(item_id)
    movements = item.movements
    return render_template("inventory/item_history.html", item=item, movements=movements)

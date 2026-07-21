"""Seed the database with an initial Super Admin account and sample reference data."""
from datetime import date
from app import create_app
from extensions import db
from models import User, Bed, InventoryItem

app = create_app()

with app.app_context():
    db.create_all()

    if not User.query.filter_by(role="super_admin").first():
        admin = User(
            staff_id="STF-1000",
            full_name="System Administrator",
            email="admin@medicore.ng",
            role="super_admin",
            department="Administration",
            is_active=True,
        )
        admin.set_password("admin123")
        db.session.add(admin)
        print("Created Super Admin: admin@medicore.ng / admin123")

    if Bed.query.count() == 0:
        wards = [("General Ward", 6), ("Maternity Ward", 4), ("ICU", 2), ("Pediatric Ward", 4)]
        for ward, count in wards:
            for i in range(1, count + 1):
                db.session.add(Bed(ward=ward, bed_number=f"{ward[:3].upper()}-{i:02d}"))
        print("Seeded beds across 4 wards.")

    if InventoryItem.query.count() == 0:
        items = [
            ("Paracetamol 500mg", "medicine", "tablets", 500, 100, 15.0, "PCM-2601", date(2027, 6, 30), "MediPharm Ltd"),
            ("Amoxicillin 500mg", "medicine", "capsules", 300, 80, 45.0, "AMX-2602", date(2027, 3, 15), "MediPharm Ltd"),
            ("Artemether-Lumefantrine", "medicine", "packs", 200, 50, 850.0, "ART-2603", date(2026, 12, 1), "Fidson Healthcare"),
            ("Surgical Gloves (Box)", "consumable", "boxes", 150, 30, 2500.0, None, None, "MedSupply Nigeria"),
            ("Syringes 5ml", "consumable", "pieces", 1000, 200, 50.0, None, None, "MedSupply Nigeria"),
            ("N95 Face Masks", "ppe", "pieces", 800, 150, 120.0, None, None, "SafeGuard PPE"),
            ("Malaria Rapid Test Kit", "reagent", "kits", 250, 60, 300.0, "MRT-2604", date(2026, 9, 20), "LabTech Reagents"),
            ("A4 Paper", "office", "reams", 40, 10, 3500.0, None, None, "Office Depot Nigeria"),
        ]
        for name, cat, unit, qty, reorder, price, batch, expiry, supplier in items:
            db.session.add(InventoryItem(
                name=name, category=cat, unit=unit, quantity_in_stock=qty,
                reorder_level=reorder, unit_price=price, batch_number=batch,
                expiry_date=expiry, supplier=supplier,
            ))
        print("Seeded initial inventory items.")

    db.session.commit()
    print("Database seeded successfully.")

import frappe

def before_tests():
    """Ensure minimal ERPNext master records exist and disable signup rate-limiting during test runs."""
    import frappe.core.doctype.user.user as user_mod
    user_mod.throttle_user_creation = lambda: None

    if not frappe.db.exists("Warehouse Type", "Transit"):
        frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert(ignore_permissions=True)
    if not frappe.db.exists("Item Group", "All Item Groups"):
        frappe.get_doc({"doctype": "Item Group", "item_group_name": "All Item Groups", "is_group": 1}).insert(ignore_permissions=True)
    if not frappe.db.exists("UOM", "Nos"):
        frappe.get_doc({"doctype": "UOM", "uom_name": "Nos"}).insert(ignore_permissions=True)
    from frappe.permissions import add_permission, update_permission_property
    for role in ("Procurement Officer", "Evaluator", "Accounting Officer"):
        add_permission("File", role, 0)
        update_permission_property("File", role, 0, "read", 1)
    frappe.db.commit()

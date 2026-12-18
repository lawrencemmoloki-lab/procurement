import frappe

def get_context(context):
    context.no_cache = 1
    token = (frappe.form_dict.get("token") or "").strip()
    if not token:
        context.unsubscribed = False
        context.message = "Missing unsubscribe token."
        return

    row_name = frappe.db.get_value(
        "Bidder Alert Subscription",
        {"unsubscribe_token": token, "active": 1},
        "name",
    )
    if not row_name:
        context.unsubscribed = False
        context.message = "This subscription link is invalid or already unsubscribed."
        return

    frappe.db.set_value("Bidder Alert Subscription", row_name, "active", 0)
    frappe.db.commit()
    context.unsubscribed = True
    context.message = "You have been unsubscribed from these tender alerts."

import frappe


def bid_query_conditions(user=None):
    user = user or frappe.session.user
    roles = set(frappe.get_roles(user))
    escaped_user = frappe.db.escape(user)

    if "Bidder" in roles and not roles.intersection({"Procurement Officer", "Evaluator", "Accounting Officer", "System Manager"}):
        return f"`tabBid`.owner = {escaped_user}"

    opened_subquery = "select tender from `tabBid Opening` where docstatus = 1"

    if "Evaluator" in roles and not roles.intersection({"Procurement Officer", "Accounting Officer", "System Manager"}):
        return (
            f"`tabBid`.tender in ({opened_subquery}) and "
            f"`tabBid`.tender in ("
            f"select te.tender from `tabTender Evaluation` te "
            f"inner join `tabEvaluation Member` em on em.parent = te.name "
            f"where em.user = {escaped_user} and em.declaration_signed = 1"
            f")"
        )

    return f"`tabBid`.tender in ({opened_subquery})"


def bid_has_permission(doc, user=None, ptype=None, **kwargs):
    if ptype == "create":
        return True
    user = user or frappe.session.user
    if doc.owner == user:
        return True
    if not frappe.db.exists("Bid Opening", {"tender": doc.tender, "docstatus": 1}):
        return False

    roles = set(frappe.get_roles(user))
    if "Evaluator" in roles and not roles.intersection({"Procurement Officer", "Accounting Officer", "System Manager"}):
        eval_name = frappe.db.get_value("Tender Evaluation", {"tender": doc.tender}, "name")
        if not eval_name or not frappe.db.exists("Evaluation Member", {
            "parent": eval_name,
            "user": user,
            "declaration_signed": 1
        }):
            return False

    if not frappe.flags.in_test and frappe.db.exists("Bid Access Log"):
        frappe.get_doc({
            "doctype": "Bid Access Log",
            "bid": doc.name,
            "tender": doc.tender,
            "accessed_by": user,
            "accessed_on": frappe.utils.now_datetime()
        }).insert(ignore_permissions=True)

    return True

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


def file_has_permission(doc, user=None, ptype=None, **kwargs):
    user = user or frappe.session.user
    if user == "Administrator" or "System Manager" in frappe.get_roles(user):
        return True

    # Check if this file belongs to a Bidder Document vault row
    vault_rows = frappe.get_all(
        "Bidder Document",
        filters={"file": doc.file_url, "parenttype": "Bidder Profile"},
        fields=["name", "parent"],
        ignore_permissions=True,
    )
    if not vault_rows:
        return None  # Fall back to standard Frappe File permissions

    owning_bidders = {r.parent for r in vault_rows}
    user_bidder = frappe.db.get_value(
        "Bidder User", {"user": user, "parenttype": "Bidder Profile"}, "parent"
    )
    if user_bidder and user_bidder in owning_bidders:
        return True

    # Organization staff may view ONLY if attached to a Bid after a submitted Bid Opening exists
    vault_names = [r.name for r in vault_rows]
    attached_bids = frappe.get_all(
        "Bid Document",
        filters={"vault_document": ["in", vault_names], "parenttype": "Bid"},
        pluck="parent",
        ignore_permissions=True,
    )
    if not attached_bids:
        return False

    for bid_name in set(attached_bids):
        bid_doc = frappe.get_doc("Bid", bid_name)
        if bid_has_permission(bid_doc, user=user, ptype="read"):
            return True

    return False

@frappe.whitelist()
def get_sanitized_bid(name):
    doc = frappe.get_doc("Bid", name)
    doc.check_permission("read")
    data = doc.as_dict()
    from bw_procurement.tendering.doctype.bid.bid import is_financial_seal_open
    if not is_financial_seal_open(doc.tender, doc.owner):
        for field in ("bid_amount", "financial_amount", "bwp_amount", "financial_score", "total_score"):
            data[field] = None
    return data

def mask_unopened_bid_version(doc, method=None):
    if doc.ref_doctype == "Bid" and doc.data:
        bid_info = frappe.db.get_value("Bid", doc.docname, ["tender", "owner"], as_dict=True)
        if bid_info:
            from bw_procurement.tendering.doctype.bid.bid import is_financial_seal_open
            if not is_financial_seal_open(bid_info.tender, bid_info.owner, user="Guest"):
                import json
                try:
                    parsed = json.loads(doc.data)
                    secret_fields = {"bid_amount", "financial_amount", "bwp_amount", "financial_score", "total_score"}
                    if "changed" in parsed:
                        parsed["changed"] = [c for c in parsed["changed"] if c[0] not in secret_fields]
                    doc.data = json.dumps(parsed)
                except Exception:
                    pass

import frappe
from frappe.model.document import Document
from frappe.rate_limiter import rate_limit
from frappe.utils import date_diff, get_datetime, get_url, now_datetime


class Tender(Document):
    def validate(self):
        if self.organization:
            org_status = frappe.db.get_value("Organization", self.organization, "status")
            if org_status != "Approved":
                frappe.throw(
                    f"Organization must be Approved before creating or publishing tenders (current status: {org_status})."
                )

        if self.method != "Open domestic bidding" and not (self.method_justification or "").strip():
            frappe.throw("Method justification is required for non-open procurement methods (s.53(3)).")

        if not self.is_new() and self.status == "Published":
            old_doc = self.get_doc_before_save()
            if old_doc and old_doc.status == "Published":
                for field in ("requisition", "method", "method_justification", "reference_price", "price_guide_ref"):
                    if self.get(field) != old_doc.get(field):
                        frappe.throw(f"Cannot modify {field} after the Tender is Published.")

    @frappe.whitelist()
    @rate_limit(limit=10, seconds=60)
    def publish(self):
        policy_name = frappe.db.get_value("Procurement Policy", {"organization": self.organization}, "name")
        policy = frappe.get_doc("Procurement Policy", policy_name) if policy_name else None

        if policy and policy.get("require_requisition"):
            if not self.requisition:
                frappe.throw("An approved Procurement Requisition is required before publishing this Tender.")
            req = frappe.get_doc("Procurement Requisition", self.requisition)
            if req.docstatus != 1 or req.get("workflow_state") != "Approved":
                frappe.throw("The linked Procurement Requisition must be Approved before publishing.")
            if policy.get("require_funds_confirmation") and not req.funds_confirmed_by:
                frappe.throw("Funds must be confirmed on the Procurement Requisition before publishing (s.69).")

        # Method-specific minimum bidding period (Reg 13)
        min_days = policy.get("min_bidding_period_days") if policy else 0
        if policy:
            for rule in policy.get("method_rules", []):
                if rule.method == self.method:
                    min_days = rule.min_bidding_period_days
                    break

        if min_days and self.closing_datetime:
            days_open = date_diff(get_datetime(self.closing_datetime), now_datetime())
            if days_open < min_days:
                frappe.throw(f"Closing date must be at least {min_days} days from publication for {self.method} (Reg 13).")

        self.status = "Published"
        self.published_on = now_datetime()
        self.save()
        if self.requisition:
            plan_item = frappe.db.get_value("Procurement Requisition", self.requisition, "plan_item")
            if plan_item:
                frappe.db.set_value("Plan Item", plan_item, "status", "Tendered")

    def on_update(self):
        for row in self.get("invited_bidders", []):
            if not row.token:
                token = frappe.generate_hash(length=24)
                invited_on = now_datetime()
                response = row.response or "Pending"
                frappe.db.set_value(
                    "Tender Invitee",
                    row.name,
                    {
                        "token": token,
                        "invited_on": invited_on,
                        "response": response,
                    },
                )
                row.token = token
                row.invited_on = invited_on
                row.response = response

                users = frappe.get_all(
                    "Bidder User",
                    filters={"parent": row.bidder, "parenttype": "Bidder Profile"},
                    pluck="user",
                )
                if users:
                    url = get_url(f"/invitation?token={token}")
                    try:
                        frappe.sendmail(
                            recipients=users,
                            subject=f"Invitation to Bid: {self.title}",
                            message=f"You have been invited to participate in tender <b>{self.title}</b>. Respond here: <a href='{url}'>{url}</a>",
                        )
                    except frappe.OutgoingEmailError:
                        pass

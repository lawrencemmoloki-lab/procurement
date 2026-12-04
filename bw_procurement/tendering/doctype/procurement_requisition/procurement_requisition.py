import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime
from bw_procurement.utils import check_approval_limit

class ProcurementRequisition(Document):
    def validate(self):
        total = 0
        for row in self.get("items", []):
            row.estimated_total = (row.quantity or 0) * (row.estimated_unit_cost or 0)
            total += row.estimated_total
        self.estimated_total = total

        if not self.plan_item and not (self.outside_plan_justification or "").strip():
            frappe.throw("Justification is mandatory for requisitions outside the Annual Procurement Plan.")

        state = self.get("workflow_state")
        if state == "Funds Confirmed" and not self.funds_confirmed_by:
            self.funds_confirmed_by = frappe.session.user
            self.funds_confirmed_on = now_datetime()

        if state == "Approved" or self.docstatus == 1:
            if not self.plan_item:
                if "Accounting Officer" not in frappe.get_roles() and frappe.session.user != "Administrator":
                    frappe.throw("Only the Accounting Officer can approve a requisition outside the Annual Procurement Plan (Reg 10(3)).", frappe.PermissionError)
            check_approval_limit(self.organization, "Approve Requisition", self.estimated_total)

    def on_submit(self):
        if self.plan_item:
            frappe.db.set_value("Plan Item", self.plan_item, "status", "Requisitioned")

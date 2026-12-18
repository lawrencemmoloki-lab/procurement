import frappe
from frappe.model.document import Document
from frappe.utils import getdate, today, add_days
from frappe.rate_limiter import rate_limit 

class ProcurementContract(Document):
    def before_insert(self):
        if self.award and not self.bid:
            self.bid = frappe.db.get_value("Award Decision", self.award, "bid")
        if self.bid:
            bid_data = frappe.db.get_value("Bid", self.bid, ["bidder", "bid_amount", "owner"], as_dict=True)
            if bid_data:
                self.bidder = bid_data.bidder
                self.contract_value = bid_data.bid_amount
                if bid_data.owner:
                    self.owner = bid_data.owner

    def validate(self):
        award = frappe.db.get_value(
            "Award Decision",
            self.award,
            ["docstatus", "decision", "cooling_off_end"],
            as_dict=True
        )
        if not award or award.docstatus != 1 or award.decision != "Award":
            frappe.throw("Contract requires a submitted Award Decision.")

        if award.cooling_off_end and getdate(today()) <= getdate(award.cooling_off_end):
            frappe.throw("Contract cannot be created until the cooling-off period has ended.")

        open_complaint = frappe.db.exists("Complaint", {
            "tender": self.tender,
            "status": ["in", ["Received", "Under Review"]]
        })
        if open_complaint:
            frappe.throw("Cannot proceed with Contract while a Complaint is open on this tender.")

        if self.signed_on and award.cooling_off_end:
            if getdate(self.signed_on) > add_days(getdate(award.cooling_off_end), 21):
                frappe.msgprint("Warning: Contract signed more than 21 days after cooling-off ended (Reg 68(3)).")

        if (self.get("advance_payment") or 0) > 0 and not self.get("advance_security_waived_by_ao"):
            if not (self.get("performance_security_amount") or 0):
                frappe.throw("Advance payment requires security unless waived by the Accounting Officer (Reg 110).")

    @frappe.whitelist()
    @rate_limit(limit=10, seconds=60)
    def create_purchase_order(self):
        if not frappe.has_permission("Purchase Order", "create"):
            frappe.throw("You do not have permission to create a Purchase Order.", frappe.PermissionError)

        if self.purchase_order:
            return self.purchase_order

        bidder_doc = frappe.get_doc("Bidder Profile", self.bidder)
        supplier = frappe.db.get_value("Supplier", {"bidder_profile": self.bidder}, "name")
        if not supplier:
            sup_doc = frappe.get_doc({
                "doctype": "Supplier",
                "supplier_name": bidder_doc.company_name,
                "bidder_profile": self.bidder
            }).insert(ignore_permissions=True)
            supplier = sup_doc.name

        if not frappe.db.exists("Item", "Tender award"):
            if not frappe.db.exists("Item Group", "All Item Groups"):
                frappe.get_doc({"doctype": "Item Group", "item_group_name": "All Item Groups", "is_group": 1}).insert(ignore_permissions=True)
            if not frappe.db.exists("UOM", "Nos"):
                frappe.get_doc({"doctype": "UOM", "uom_name": "Nos"}).insert(ignore_permissions=True)
            frappe.get_doc({
                "doctype": "Item",
                "item_code": "Tender award",
                "item_name": "Tender award",
                "item_group": "All Item Groups",
                "stock_uom": "Nos",
                "is_stock_item": 0
            }).insert(ignore_permissions=True)

        tender_org = frappe.db.get_value("Tender", self.tender, "organization")
        company = frappe.db.get_value("Organization", tender_org, "company")
        if not company:
            frappe.throw("Organization is not linked to an ERPNext Company.")

        schedule_date = self.end_date or add_days(today(), 30)
        year = str(today())[:4]
        if not frappe.db.sql("SELECT name FROM `tabFiscal Year Company` WHERE company=%s", company):
            fy_name = f"{year}-{company}"
            if not frappe.db.exists("Fiscal Year", fy_name):
                frappe.get_doc({
                    "doctype": "Fiscal Year",
                    "year": fy_name,
                    "year_start_date": f"{year}-01-01",
                    "year_end_date": f"{year}-12-31",
                    "companies": [{"company": company}],
                }).insert(ignore_permissions=True)
        po = frappe.get_doc({
            "doctype": "Purchase Order",
            "supplier": supplier,
            "company": company,
            "schedule_date": schedule_date,
            "items": [{
                "item_code": "Tender award",
                "qty": 1,
                "rate": self.contract_value,
                "schedule_date": schedule_date
            }]
        }).insert()

        self.db_set("purchase_order", po.name)
        return po.name

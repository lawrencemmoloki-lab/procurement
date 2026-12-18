import frappe
from frappe.model.document import Document
from frappe.utils import add_days, flt, getdate, today

class CallOffOrder(Document):
    def validate(self):
        fw = frappe.get_doc("Framework Agreement", self.framework)
        if fw.docstatus != 1:
            frappe.throw("Call-Off Orders require a submitted Framework Agreement.")

        ord_date = getdate(self.order_date or today())
        if (fw.valid_from and ord_date < getdate(fw.valid_from)) or (fw.valid_upto and ord_date > getdate(fw.valid_upto)):
            frappe.throw("Call-Off Order date is outside the Framework Agreement validity window.")

        price_map = {row.item: flt(row.unit_price) for row in fw.get("items", [])}
        total = 0.0
        for row in self.get("items", []):
            if row.item not in price_map:
                frappe.throw(f"Item {row.item} is not covered by Framework Agreement {fw.name}.")
            if flt(row.qty) <= 0:
                frappe.throw("Call-Off quantity must be greater than zero.")
            row.unit_price = price_map[row.item]
            row.amount = round(flt(row.qty) * flt(row.unit_price), 2)
            total += row.amount

        self.total_amount = round(total, 2)

        prior_used = frappe.db.sql(
            """SELECT COALESCE(SUM(total_amount), 0) FROM `tabCall-Off Order`
               WHERE framework = %s AND docstatus = 1 AND name != %s""",
            (fw.name, self.name or ""),
        )[0][0]
        if (flt(prior_used) + self.total_amount) > flt(fw.max_value):
            frappe.throw("Call-Off Order exceeds the remaining Framework Agreement maximum value (Reg 73).")

    def on_submit(self):
        fw = frappe.get_doc("Framework Agreement", self.framework)
        prior_used = frappe.db.sql(
            """SELECT COALESCE(SUM(total_amount), 0) FROM `tabCall-Off Order`
               WHERE framework = %s AND docstatus = 1""",
            (fw.name,),
        )[0][0]
        fw.db_set("utilized_value", flt(prior_used))

        if flt(fw.max_value) > 0 and (flt(prior_used) / flt(fw.max_value)) >= 0.80:
            subj = f"Framework Agreement Nearing Maximum (80%+): {fw.name}"
            if not frappe.db.exists("Notification Log", {"subject": subj}):
                officers = frappe.get_all("Has Role", filters={"role": "Procurement Officer", "parenttype": "User"}, pluck="parent")
                for u in set(officers):
                    frappe.get_doc({
                        "doctype": "Notification Log", "for_user": u, "subject": subj,
                        "type": "Alert", "document_type": "Framework Agreement", "document_name": fw.name,
                    }).insert(ignore_permissions=True)

        company = frappe.db.get_value("Organization", fw.organization, "company")
        if company and not self.purchase_order:
            year = str(today())[:4]
            if not frappe.db.sql("SELECT name FROM `tabFiscal Year Company` WHERE company=%s", company):
                fy_name = f"{year}-{company}"
                if not frappe.db.exists("Fiscal Year", fy_name):
                    frappe.get_doc({
                        "doctype": "Fiscal Year", "year": fy_name,
                        "year_start_date": f"{year}-01-01", "year_end_date": f"{year}-12-31",
                        "companies": [{"company": company}],
                    }).insert(ignore_permissions=True)
            sched = add_days(self.order_date or today(), 14)
            po = frappe.get_doc({
                "doctype": "Purchase Order",
                "supplier": fw.supplier,
                "company": company,
                "schedule_date": sched,
                "items": [{"item_code": r.item, "qty": r.qty, "rate": r.unit_price, "schedule_date": sched} for r in self.items],
            }).insert(ignore_permissions=True)
            self.db_set("purchase_order", po.name)

import frappe
from frappe.model.document import Document

class BidderProfile(Document):
    def validate(self):
        for row in self.get("documents", []):
            if row.file:
                file_doc = frappe.db.get_value("File", {"file_url": row.file}, ["name", "is_private", "file_url"], as_dict=True)
                if file_doc and not file_doc.is_private:
                    f = frappe.get_doc("File", file_doc.name)
                    f.is_private = 1
                    f.save(ignore_permissions=True)
                    row.file = f.file_url

        for sub in self.get("alert_subscriptions", []):
            if not sub.unsubscribe_token:
                sub.unsubscribe_token = frappe.generate_hash(length=32)

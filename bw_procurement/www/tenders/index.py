import hashlib
import json
import frappe
from frappe.utils import cint

ALLOWED_FILTERS = {"procurement_class", "category", "closing_from", "closing_to", "organization", "method"}
PAGE_LENGTH = 20
CACHE_PREFIX = "bw_procurement:tenders_list:"

def clear_tenders_cache():
    frappe.cache.delete_keys(CACHE_PREFIX)

def get_context(context):
    context.no_cache = 1
    clean_params = {k: (frappe.form_dict.get(k) or "").strip() for k in ALLOWED_FILTERS if (frappe.form_dict.get(k) or "").strip()}
    page = max(cint(frappe.form_dict.get("page")) or 1, 1)

    cache_key = CACHE_PREFIX + hashlib.sha256(json.dumps({"page": page, "filters": clean_params}, sort_keys=True).encode()).hexdigest()[:16]
    cached = frappe.cache.get_value(cache_key)
    if cached:
        for k, v in cached.items():
            context[k] = v
        return

    limit_start = (page - 1) * PAGE_LENGTH
    suspended_orgs = frappe.get_all("Organization", filters={"status": "Suspended"}, pluck="name", ignore_permissions=True)

    filters = [["Tender", "status", "=", "Published"], ["Tender", "visibility", "!=", "Invite Only"]]
    if suspended_orgs:
        filters.append(["Tender", "organization", "not in", suspended_orgs])
    for key in ("procurement_class", "organization", "method"):
        if clean_params.get(key):
            filters.append(["Tender", key, "=", clean_params[key]])
    if clean_params.get("closing_from"):
        filters.append(["Tender", "closing_datetime", ">=", f"{clean_params['closing_from']} 00:00:00"])
    if clean_params.get("closing_to"):
        filters.append(["Tender", "closing_datetime", "<=", f"{clean_params['closing_to']} 23:59:59"])

    if clean_params.get("category"):
        matching_tenders = frappe.get_all("Tender Category", filters={"parenttype": "Tender", "category": clean_params["category"]}, pluck="parent", ignore_permissions=True)
        if not matching_tenders:
            result = {"tenders": [], "total_count": 0, "page": page, "total_pages": 1, "filters": clean_params}
            _populate_dropdowns(result, suspended_orgs)
            frappe.cache.set_value(cache_key, result, expires_in_sec=60)
            for k, v in result.items():
                context[k] = v
            return
        filters.append(["Tender", "name", "in", list(set(matching_tenders))])

    total_count = len(frappe.get_all("Tender", filters=filters, pluck="name", ignore_permissions=True))
    tenders = frappe.get_all(
        "Tender", filters=filters,
        fields=["name", "title", "organization", "method", "procurement_class", "published_on", "closing_datetime"],
        order_by="closing_datetime asc", limit_start=limit_start, limit_page_length=PAGE_LENGTH, ignore_permissions=True,
    )

    result = {
        "tenders": tenders, "total_count": total_count, "page": page,
        "total_pages": max((total_count + PAGE_LENGTH - 1) // PAGE_LENGTH, 1), "filters": clean_params,
    }
    _populate_dropdowns(result, suspended_orgs)
    frappe.cache.set_value(cache_key, result, expires_in_sec=60)
    for k, v in result.items():
        context[k] = v

def _populate_dropdowns(target, suspended_orgs):
    org_filters = {"status": ["!=", "Suspended"]} if suspended_orgs else {}
    target["organizations"] = frappe.get_all("Organization", filters=org_filters, fields=["name", "organization_name"], order_by="organization_name asc", ignore_permissions=True)
    target["categories"] = frappe.get_all("Category Code", fields=["name", "description as category_name"], order_by="name asc", ignore_permissions=True)

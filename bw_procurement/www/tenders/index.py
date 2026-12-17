import frappe
from frappe.utils import cint

ALLOWED_FILTERS = {
    "procurement_class",
    "category",
    "closing_from",
    "closing_to",
    "organization",
    "method",
}

PAGE_LENGTH = 20


def get_context(context):
    context.no_cache = 1

    # Strict whitelist sanitization of query params
    clean_params = {
        k: (frappe.form_dict.get(k) or "").strip()
        for k in ALLOWED_FILTERS
        if (frappe.form_dict.get(k) or "").strip()
    }

    page = max(cint(frappe.form_dict.get("page")) or 1, 1)
    limit_start = (page - 1) * PAGE_LENGTH

    # Exclude Suspended organizations
    suspended_orgs = frappe.get_all(
        "Organization",
        filters={"status": "Suspended"},
        pluck="name",
        ignore_permissions=True,
    )

    filters = [
        ["Tender", "status", "=", "Published"],
        ["Tender", "visibility", "!=", "Invite Only"],
    ]

    if suspended_orgs:
        filters.append(["Tender", "organization", "not in", suspended_orgs])

    if clean_params.get("procurement_class"):
        filters.append(["Tender", "procurement_class", "=", clean_params["procurement_class"]])

    if clean_params.get("organization"):
        filters.append(["Tender", "organization", "=", clean_params["organization"]])

    if clean_params.get("method"):
        filters.append(["Tender", "method", "=", clean_params["method"]])

    if clean_params.get("closing_from"):
        filters.append(["Tender", "closing_datetime", ">=", f"{clean_params['closing_from']} 00:00:00"])

    if clean_params.get("closing_to"):
        filters.append(["Tender", "closing_datetime", "<=", f"{clean_params['closing_to']} 23:59:59"])

    if clean_params.get("category"):
        matching_tenders = frappe.get_all(
            "Tender Category",
            filters={"parenttype": "Tender", "category": clean_params["category"]},
            pluck="parent",
            ignore_permissions=True,
        )
        if not matching_tenders:
            context.tenders = []
            context.total_count = 0
            context.page = page
            context.total_pages = 1
            context.filters = clean_params
            _populate_dropdowns(context, suspended_orgs)
            return
        filters.append(["Tender", "name", "in", list(set(matching_tenders))])

    total_count = len(
        frappe.get_all(
            "Tender",
            filters=filters,
            pluck="name",
            ignore_permissions=True,
        )
    )

    tenders = frappe.get_all(
        "Tender",
        filters=filters,
        fields=[
            "name",
            "title",
            "organization",
            "method",
            "procurement_class",
            "published_on",
            "closing_datetime",
        ],
        order_by="closing_datetime asc",
        limit_start=limit_start,
        limit_page_length=PAGE_LENGTH,
        ignore_permissions=True,
    )

    context.tenders = tenders
    context.total_count = total_count
    context.page = page
    context.total_pages = max((total_count + PAGE_LENGTH - 1) // PAGE_LENGTH, 1)
    context.filters = clean_params
    _populate_dropdowns(context, suspended_orgs)


def _populate_dropdowns(context, suspended_orgs):
    org_filters = {"status": ["!=", "Suspended"]} if suspended_orgs else {}
    context.organizations = frappe.get_all(
        "Organization",
        filters=org_filters,
        fields=["name", "organization_name"],
        order_by="organization_name asc",
        ignore_permissions=True,
    )
    context.categories = frappe.get_all(
        "Category Code",
        fields=["name", "description as category_name"],
        order_by="name asc",
        ignore_permissions=True,
    )

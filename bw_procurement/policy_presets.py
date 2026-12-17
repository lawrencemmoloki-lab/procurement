import frappe

PUBLIC_PRESET = {
    "mode": "Public (act-aligned)",
    "min_bidding_period_days": 10,
    "min_evaluators": 3,
    "cooling_off_days": 10,
    "price_tolerance_percent": 15,
    "registration_required": 1,
    "sealed_bids_required": 1,
    "oversight_review_required": 1,
    "complaint_decision_days": 14,  # Chosen over 20; rationale in docs/DECISIONS.md (Reg 55(16) vs Reg 175)
}

PRIVATE_PRESET = {
    "mode": "Private (simple)",
    "min_bidding_period_days": 3,
    "min_evaluators": 1,
    "cooling_off_days": 0,
    "price_tolerance_percent": 0,
    "registration_required": 0,
    "sealed_bids_required": 0,
    "oversight_review_required": 0,
    "complaint_decision_days": 7,
}

PUBLIC_METHOD_RULES = [
    {"method": "Open domestic bidding", "min_bidding_period_days": 10, "needs_justification": 0},
    {"method": "Request for quotations", "min_bidding_period_days": 3, "needs_justification": 0},  # Reg 13(2)
]


def apply_preset(policy, mode: str):
    """Apply Public (act-aligned) or Private (simple) defaults to a Procurement Policy document."""
    raw = (mode or "Public").strip()
    is_public = raw in ("Public", "Public (act-aligned)")
    is_private = raw in ("Private", "Private (simple)")
    if not (is_public or is_private):
        frappe.throw(f"Invalid policy preset mode: {raw}")

    values = PUBLIC_PRESET if is_public else PRIVATE_PRESET
    for fieldname, val in values.items():
        if policy.meta.has_field(fieldname):
            policy.set(fieldname, val)

    if policy.meta.has_field("method_rules"):
        policy.set("method_rules", [])
        if is_public:
            for rule in PUBLIC_METHOD_RULES:
                policy.append("method_rules", dict(rule))

    return policy

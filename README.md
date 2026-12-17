[![CI](https://github.com)](https://github.com)

[![CI](https://github.com)](https://github.com)

[![CI](https://github.com)](https://github.com)

# BW Procurement

A two-sided tender platform built on Frappe and ERPNext. Organizations
(government or private) publish tenders, and bidders respond, on one site.

> Status: in development. Learning project, not an official procurement system.

## What it does

- Organizations create, publish and evaluate tenders in the Frappe Desk.
- Bidders register, browse public tenders and submit sealed bids on a portal.
- Rules are set per organization through a Procurement Policy, with a
  **Public (Act-aligned)** preset and a **Private (simple)** preset.

## Features

- [x] Organizations, Procurement Policy, Bidder Profile, Category Code taxonomy
- [x] Tender creation and publishing, with a public `/tenders` page
- [x] Bidder registration and sealed bid submission
- [x] Bid opening with witnesses, and bid confidentiality until opening
- [x] Evaluation sheets, evaluation report and award decision
- [x] Debrief requests, complaints and cooling-off
- [x] Contract and ERPNext Purchase Order creation
- [x] Annual plan, requisition, funds confirmation and approval limits
- [x] Price-reasonableness check against a reference price

## Roles

Procurement Officer, Evaluator, Accounting Officer, Finance Officer, Bidder,
System Manager.

## How it is organised

| Module | Contents |
| --- | --- |
| Procurement Masters | Organization, Procurement Policy, Bidder Profile, Category Code |
| Tendering | Tender, Bid, Bid Opening, Evaluation, Award, Complaint, Contract |

- One site, with **Organization** as the tenant key, enforced by User Permissions.
- Bidder Profile is platform-level. ERPNext Supplier is a buyer's own vendor record.
- One state machine with optional steps switched by the policy, not a workflow per organization.

## Installation

    bench get-app <repo-url>
    bench --site <site> install-app bw_procurement
    bench --site <site> migrate

Requires Frappe and ERPNext on the same version-16 branch.

## Rule sources

Workflows follow the Public Procurement Act, 2021 and the Public Procurement
Regulations, 2023 (Botswana), plus PPRA Circular 2 of 2026 and the registration
codes document. Thresholds, periods and margins are configurable, because many
are set by Authority guidelines. Verify against the official sources before
relying on any rule.

## Known limitations

- The platform administrator and database administrators can read all data.
  Sealed-bid protection relies on Frappe permissions and audit logs only.
- Not a replacement for the National eProcurement System or for notices that
  the Act requires public bodies to publish.
- Supplies only in v1. Works and consultancy categories are in the taxonomy
  but have no dedicated workflow.

## Documentation

- `docs/SCOPE.md` has the scope, roles and trust and permissions design.
- `docs/DECISIONS.md` has dated design decisions with reasons.
- docs/PRIVACY.md has personal/company data inventory, access controls, and retention rules.
- docs/PERMISSION_MATRIX.md has the role-level permission audit table.

## Testing

    bench --site <site> set-config allow_tests true
    bench --site <site> run-tests --app bw_procurement

## Author

lawrencemmoloki https://github.com/lawrencemmoloki-lab

## Licence

mit
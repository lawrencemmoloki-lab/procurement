# Privacy, Access Control, and Data Retention

## 1. Regulatory Baseline
This platform processes personal and corporate procurement data in Botswana. Compliance is aligned with:
- **Data Protection Act, 2024 (Act No. 18 of 2024)** — commenced on **14 January 2025** (repealing the Data Protection Act, 2018), overseen by the **Information and Data Protection Commission (IDPC)**.
- **Public Procurement Act, 2021** and **Public Procurement Regulations, 2023** (specifically **Regulation 126(4)** on procurement record retention).

*(Note: This project is a learning/reference implementation and must undergo formal legal and DPO review before processing live public-sector personal data.)*

## 2. Personal and Company Data Held

| Data Category | Doctypes / Records | Data Elements | Lawful Basis (DPA 2024) |
|---|---|---|---|
| **System & Organization Users** | `User`, `User Permission` | Full name, work email, role assignments, organization tenant scope | Contractual necessity & public/legal duty |
| **Bidder Profiles & Compliance Vault** | `Bidder Profile`, attached certificates | Company name, CIPA registration number, PPRA code/status, tax clearance, contact email/phone, beneficial/director details on uploaded certificates | Pre-contractual steps & statutory procurement qualification |
| **Procurement & Bid Records** | `Tender`, `Bid`, `Bid Opening`, `Evaluation Sheet`, `Award Decision`, `Complaint`, `Procurement Contract` | Financial offers, technical proposals, evaluator scores, conflict-of-interest declarations, witness names, contract values | Statutory procurement obligations & contract performance |

## 3. Who Can Read Each Record
- **Platform Administrator (`System Manager`):** Full system administration across tenants.
- **Organization Staff (`Procurement Officer`, `Accounting Officer`, `Finance Officer`, `Evaluator`, `Organization Admin`):** Scoped strictly to their own `Organization` via Frappe `User Permissions`.
  - **Sealed-Bid Confidentiality:** Bid amounts and financial attachments are blocked from reading before a submitted `Bid Opening` record exists.
  - **Evaluator Isolation:** Evaluators cannot read bids until they have signed a conflict-of-interest declaration for that tender.
- **Bidders (`Bidder`):** Can read public `Tender` listings on `/tenders`, their own `Bidder Profile`, and only their own `Bid`, `Debrief Request`, `Complaint`, and `Procurement Contract` records (`if_owner` / `permission_query_conditions`).
- **Public (`Guest`):** Can read published, non-suspended `Tender` notices and sanitized public award notices (excluding sensitive details and cancelled awards).

## 4. Data Retention & Disposal Schedule
- **Procurement & Bid Records (Reg 126(4)):** In accordance with **Regulation 126(4) of the Public Procurement Regulations, 2023**, all tender notices, bid submissions, opening minutes, evaluation sheets/reports, award decisions, complaints, and contract documents must be retained for **at least five (5) years after the end/completion of the contract** (or after cancellation/final decision where no contract is awarded).
- **Bidder Compliance Certificates:** Retained alongside the procurement record for any tender in which the bidder participated (minimum 5 years post-contract per Reg 126(4)); superseded profile documents not tied to a submitted bid may be purged upon bidder request under DPA 2024 s. 23.
- **Inactive User Accounts:** Disabled upon role termination; audit trails (`Bid Access Log`, `Version`, `Comment`) are preserved in immutable form for statutory audit purposes.

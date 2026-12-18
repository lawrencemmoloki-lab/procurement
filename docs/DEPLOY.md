# Production Deployment & Upgrade Guide (Frappe v16)

## 1. Server Preparation & Production Setup
- **OS & Stack:** Ubuntu 24.04 LTS, Python 3.14, Node.js 20+, MariaDB 10.11+, Redis 7+.
- **Wire Nginx & Supervisor (Frappe v16):**
  ```bash
  sudo bench setup production frappe
  bench --site procurement.bw set-config developer_mode 0
  bench --site procurement.bw set-config allow_tests 0
  bench --site procurement.bw scheduler enable
  ```
- **TLS (Let's Encrypt):** `sudo bench setup lets-encrypt procurement.bw`

## 2. Upgrade & Rollback
1. Backup: `bench --site procurement.bw backup --with-files`
2. Practice restore + `bench migrate` on staging first.
3. Upgrade production: `bench update --patch && bench --site procurement.bw migrate && bench build --app bw_procurement && sudo supervisorctl restart all`
4. Rollback: restore pre-upgrade backup (`bench --site procurement.bw restore ...`), checkout previous git tag, and restart Supervisor.

## 3. Smoke Checklist
1. Login as `Procurement Officer` (2FA verified; Org-scoped Desk access).
2. Publish `Tender` (`status = Published`; `/tenders` cache invalidated).
3. Submit `Bid` with vault attachment (`is_private = 1`; hidden before opening).
4. Submit `Bid Opening` with witnesses (bid & vault file become readable to officers).
5. Submit `Evaluation Sheet` + `Evaluation Report` (ranked results + price check).
6. Submit `Award Decision` as `Accounting Officer` (cooling-off active).
7. Lodge & dismiss `Complaint` (contract creation unblocked after dismissal).
8. Create `Procurement Contract` & generate ERPNext `Purchase Order`.

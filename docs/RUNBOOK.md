# Operations Runbook: Backups, Restore Drills, and Monitoring

## 1. Automated Nightly Backups & Off-Server Copy
```cron
0 2 * * * cd /home/frappe/frappe-bench && /usr/local/bin/bench --site procurement.bw backup --with-files >> /var/log/bw_backup.log 2>&1
30 2 * * * rclone sync /home/frappe/frappe-bench/sites/procurement.bw/private/backups remote:bw-procurement-backups/
```

## 2. Monthly Restore Drill Procedure & Log
1. Create clean staging site: `bench new-site restore-drill.localhost`
2. Restore database + private/public files: `bench --site restore-drill.localhost restore <db.sql.gz> --with-private-files <private.tar> --with-public-files <public.tar>`
3. Run `bench --site restore-drill.localhost migrate`, verify record counts, and drop staging site.

| Date | Backup Source | Target Site | Result |
|---|---|---|---|
| 2026-12-17 | `procurement.localhost` (`--with-files`) | `restore-drill.localhost` | **PASS** — DB + private vault files restored cleanly; `migrate` succeeded. |

## 3. Error Monitoring & Email Deliverability
- **Error Log Retention:** 30 days (`Log Settings`).
- **Alert Routing:** HTTP 500 errors and scheduler job failures (`check_vault_document_expiry`, `send_tender_subscription_alerts`) alert `System Manager`.
- **Email Deliverability:** Configure SPF and DKIM DNS records on the sending domain and verify via `frappe.sendmail` test.

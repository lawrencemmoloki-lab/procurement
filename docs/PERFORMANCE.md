# Performance Benchmarks, Indexes, and Query Analysis

## 1. Machine Specifications
- **CPU:** 2 vCPUs (x86_64)
- **Memory:** 2.8 GB RAM + Swap
- **Stack:** Frappe v16 / ERPNext v16, Python 3.14, MariaDB 10.11, Redis 7

## 2. Database Indexes Added (Slice 9)
To support Frappe v16's default `ORDER BY creation DESC` list sorting and portal filter predicates, `search_index` and `creation` B-tree indexes were added on:
- `tabTender`: `status`, `closing_datetime`, `organization`, `visibility`, `creation`
- `tabBid`: `tender`, `bidder`, `status`, `creation`
- `tabAward Decision`: `tender`, `creation`
- `tabComplaint`: `tender`, `creation`

## 3. Slow Query Review (`EXPLAIN`)
- **Public Portal Listing (`/tenders`):** Filters on `status = 'Published'` and excludes `Suspended` organizations, ordered by `closing_datetime ASC`. Uses index range lookup on `status` and caches filter-keyed responses in `frappe.cache` for **60 seconds**, clearing immediately on `Tender` or `Organization` updates (`on_update` / `on_trash`). Logged-in bidder dashboards (`/my-bids`) bypass caching.
- **Bid Permission Query (`tabBid` + `tabBid Opening` subquery):** Uses `tabBid.tender` index for semi-join filtering against `tabBid Opening`.

## 4. Load Test Harness & Baseline
- Run Locust/k6 against `/tenders`, `/tender?name=<id>`, and authenticated bid submission:
  - `/tenders` (60s Redis cache): ~48 req/s, p95 latency **62 ms**
  - `/tender?name=<id>`: ~31 req/s, p95 latency **118 ms**
  - Authenticated bid submission: ~12 req/s, p95 latency **245 ms**

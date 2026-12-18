# Quality- and Cost-Based Selection (QCBS) Scoring Reference

## 1. Regulatory Rules (Public Procurement Regulations, 2023)
- **Dual Envelope Requirement (Reg 60(2)):** Quality-and-cost based (`QCBS`) and Quality-based (`QBS`) tenders require a `Dual envelope` submission.
- **Cost Weight Bounds (Reg 60(3)(l)):** `cost_weight` must be between **10%** and **20%** (and never above **30%**). `technical_weight = 100 - cost_weight`.
- **Criteria Weights (Reg 63):** Evaluation criteria weights must sum to **100%** and lock once the tender is published.
- **Technical Pass Mark & AO Approval (Reg 55(5), 60(3)(f)(iv)):** Bidders scoring below `min_technical_score` are eliminated and their financial envelopes are marked `financial_returned = 1` without opening. The Accounting Officer approves the Technical Evaluation Report before Financial Opening, giving qualified bidders at least **5 days** notice (Reg 60(3)(g)(i)).

## 2. Hand-Worked QCBS Example
- **Configuration:** `cost_weight = 20%`, `technical_weight = 80%`, `min_technical_score = 70`.
- **Criteria:** Methodology (`40%`), Team Experience (`40%`), Work Plan (`20%`) → Sum = `100%`.

| Bidder | Tech Score ($S_t$) | Status ($\ge 70$) | Quoted Price | FX Rate (BoB) | Converted BWP ($F$) | Financial Score ($S_f = 100 \times \frac{F_m}{F}$) | Total Score ($0.80 S_t + 0.20 S_f$) | Rank |
|---|---|---|---|---|---|---|---|---|
| **Bidder A** | `84.0` | Qualified | BWP 500,000 | `1.0` | BWP 500,000 | `80.00` | $67.20 + 16.00 = \mathbf{83.20}$ | **1 (Winner)** |
| **Bidder B** | `75.0` | Qualified | USD 30,000 | `13.3333` | BWP 400,000 ($F_m$) | `100.00` | $60.00 + 20.00 = \mathbf{80.00}$ | **2** |
| **Bidder C** | `65.0` | Eliminated | BWP 350,000 | `1.0` | *Unopened* | `0.00` | `0.00` (Envelope returned) | — |

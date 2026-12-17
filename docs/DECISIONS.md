
## 2026-12-17: Public Preset Complaint Decision Window (14 Days vs. 20 Days)
- **Context:** In Botswana's Public Procurement Regulations, 2023, Regulation 55(16) and Regulation 175 state differing timelines (14 days vs. 20 days) for deciding procurement complaints.
- **Decision:** Set `complaint_decision_days = 14` in the `Public` preset (`bw_procurement/policy_presets.py`).
- **Reason:** Choosing the stricter 14-day statutory ceiling guarantees compliance with both provisions—any decision resolved within 14 days automatically satisfies a 20-day limit, whereas a 20-day default would breach the 14-day rule under Regulation 55(16). Organizations that require 20 days can still override `complaint_decision_days` on their `Procurement Policy`.

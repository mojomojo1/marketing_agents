# SOP-CAP-2027-02: Charter Aircraft Seat Load-Factor & Margin Guardrails

**Owner:** Aurora Airline Yield Management & Commercial Trading

## 1. Charter Capacity Ceiling (`92%` Load-Factor Cap)
Unlike pure digital retail, package holiday profitability is bounded by physical charter seat inventory and guaranteed hotel allotments.
- **Hard Guardrail:** Whenever a destination corridor's `charter_load_factor >= 0.92` (`CapacityConstrainedCharter`, e.g., `DEST-RVN` Lapland at `93%`), paid acquisition expansion MUST be blocked—even if campaign `iROAS` looks strong—because incremental clicks bid up auction CPCs without available seats to sell.
- **Reallocation Target:** Redirect freed media budget toward `ScalableSunCorridor` destinations with `charter_load_factor < 0.90` and `gross_margin_pct >= 0.21` (e.g., Crete `79%`, Rhodes `76%`, Gran Canaria `82%`).

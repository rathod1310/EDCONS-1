# Standard ERPNext vs custom (dependency map)

| Requirement | Uses standard ERPNext | Custom in `edcon_foundry` |
|---|---|---|
| Customer, price lists, customer-wise rates | Customer, Price List, Item Price, Pricing Rule | – |
| Sales Order with A/B/C markings, specs | Sales Order (one line per marking, own rate) | Custom fields on SO Item + auto-fill from Product Spec |
| Purchasing | Purchase Order, Purchase Receipt, Purchase Return | Auto QC Hold + Foundry RM Inspection (partial approval, templates per material type) |
| Batch traceability | **Batch** + Serial & Batch Bundle | Heat / WO / SO / marking / QC status fields on Batch |
| Inventory valuation & GL | **Stock Entry** (Repack, Transfer, Issue, Receipt), Stock Ledger, perpetual inventory | Entries created by foundry docs, tagged and idempotent |
| Manufacturing | Workstation (machine master) | Foundry Work Order instead of ERPNext Work Order, because ERPNext back-flushes a fixed BOM and foundry charge is variable. Heat-based Repack replaces BOM consumption. |
| Job cards / routing | – | Product Spec route + Foundry Operation Entry (one screen for every operation, QC gates, partial completion) |
| Quality Inspection | (ERPNext QI is per-document pass/fail) | Heat QC attempts, mould inspection, visual, QTM, load test, final QC with auto checklist, NCR, override log |
| Payroll | HRMS **Additional Salary**, Salary Slip | Labour Production Entry, rate master, Labour Payment |
| Contractor payments | **Purchase Invoice**, Payment Entry | Created as drafts by Labour Payment |
| Dispatch & billing | **Delivery Note**, **Sales Invoice** | Packing Entry, QR labels, DN guard (approved lots only) |
| Reports | Stock Ledger, Stock Balance, GL, Gross Profit | 6 foundry script reports + web dashboard |
| Printing | Print Format engine | 4 Jinja print formats with QR (pyqrcode, already a Frappe dependency) |

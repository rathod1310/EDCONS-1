# EDConscastings Foundry Management (`edcon_foundry`)

A custom Frappe app for **ERPNext 16** that runs the whole foundry: sales order (A/B/C markings) → patterns → planning → raw-material inward QC → heats and melting → heat QC → mould inspection → pouring → shakeout → shot blasting, grinding, heat treatment and painting → visual, QTM and load tests → final QC → packing → delivery note and invoice. It also covers piece-rate labour, sand and scrap recovery, and actual costing and margin.

It is built on standard ERPNext (Stock Ledger, Batch, Sales Order, Purchase Receipt, Delivery Note, Accounts, HRMS Additional Salary). It never modifies ERPNext core or the stock ledger logic.

---

## Key design decision: no raw materials in any BOM

The charge mix (pig iron, steel scrap, returns, alloys) changes on **every heat**, so a fixed BOM would always be wrong. The app works like this instead:

| Step | Stock Entry (standard ERPNext) | What moves |
|---|---|---|
| **Heat → Complete Melting** | `Repack` | **OUT:** every charge line (actual item, batch and kg) · **IN:** `Molten Metal – <Grade>` kg, batch = Heat No. · **Additional cost:** power kWh × rate, coke × rate, furnace hours × rate |
| Heat QC re-test with alloy additions | `Repack` | OUT: alloy batch · IN: the same molten batch (+kg) |
| **Pouring** | `Material Transfer` | Molten batch: Melting Shop → Casting WIP (kg poured) |
| **Shakeout (Casting Production Entry)** | `Repack` | OUT: molten kg poured for that work order · IN: good castings (batch `<HEAT>-<WO>`), runner/riser scrap, rejected-casting scrap |
| Heat Close | `Repack` + `Material Issue` | Residual metal → pigs (scrap batch); slag/spill and approved variance → metal-loss account |

The result:

* Raw materials are deducted **exactly once**, from the batches actually charged. A second click is rejected.
* Cost per kg of molten metal includes melting loss and energy.
* When one heat feeds several work orders, each work order pays for the **kg it actually poured**. Cost is never split equally.
* Every casting lot carries its heat number, work order, sales order and marking. You can trace forward and backward.

## What's inside

* **54 DocTypes**: 10 masters, 21 transactions and 23 child tables (see `foundry_management/doctype`)
* **Desk workspace "Foundry"** with live shortcut counters and process cards
* **Web pages**
  * `/foundry`: shop-floor home with large tiles in process order and live pending counts
  * `/foundry/scan`: phone-camera / barcode-gun scan of any heat, lot, work order, pattern, test bar or package. Operators record operation output and visual inspection by typing numbers only.
  * `/foundry/reports`: management dashboard (KPIs, melting trend, rejection by defect, machine vs manual, customer and marking margin, pending QC, recent heats)
* **Script reports**: Heat Traceability, Melting Performance, Production Status, Work Order Profitability, Rejection Analysis, Labour Statement
* **Print formats with QR**: Heat Test Certificate, Package Labels, Lot Tag (Batch), Work Order Job Card
* **Automations**: PR → QC Hold + inspection draft; SO → spec, pattern and requirements auto-filled; plan → work orders; heat → test bars; QC failures → NCR + lot block; operation/casting entries → piece-rate labour entries; labour payment → HRMS Additional Salary / contractor Purchase Invoice; daily calibration/pattern-life alerts
* **Guard rails** (enforced on the server): see `docs/PROCESS_GUIDE.md` §Rules

## Install

```bash
cd ~/frappe-bench
bench get-app https://github.com/<your-org>/edcon_foundry   # or copy this folder into apps/
bench --site erp.edconscastings.com install-app edcon_foundry
bench --site erp.edconscastings.com migrate
bench build --app edcon_foundry
bench restart
```

Then open **Foundry Settings → Setup Foundry Defaults**. Full configuration steps are in `docs/DEPLOYMENT.md`.

Demo data (on a test site only):

```bash
bench --site test.local execute edcon_foundry.demo.setup_demo
bench --site test.local execute edcon_foundry.demo.create_demo_sales_order
bench --site test.local run-tests --app edcon_foundry
```

## Documentation

| File | For |
|---|---|
| `docs/PROCESS_GUIDE.md` | End-to-end flow, raw-material deduction, costing and the non-negotiable rules |
| `docs/USER_MANUAL.md` | Step-by-step guide per department (stores, melting, QC, production, testing, dispatch, labour, accounts) |
| `docs/DEPLOYMENT.md` | Installation, configuration, roles, go-live checklist, backup & recovery |
| `docs/API.md` | Whitelisted APIs for the web pages / integrations |
| `docs/STANDARD_VS_CUSTOM.md` | Which requirement uses standard ERPNext and which is custom |

## Developer notes

* DocType JSON is generated from `dev/gen_doctypes.py`. Edit the definitions there and re-run it; it never overwrites controllers.
* Form scripts: `dev/write_js.py`. Reports: `dev/write_reports.py`.
* Every stock movement goes through `edcon_foundry.utils.stock.make_stock_entry`. It is idempotent per (document, step) and tagged with `fdy_reference_doctype / fdy_reference_name / fdy_tag`.
* Work order progress and costing are **recomputed from submitted source documents** (`update_wo_progress`), so cancel and amend are always consistent.

# Deployment, Configuration, Go-live, Backup & Recovery

## 1. Requirements
* Frappe 16 / ERPNext 16 bench (Python and Node versions as required by v16), MariaDB.
* HRMS (optional; needed only to post employee piece-rate pay to payroll).
* Company, chart of accounts, fiscal year and default warehouses already created in ERPNext.

## 2. Install
```bash
cd ~/frappe-bench
bench get-app <git-url-or-path>/edcon_foundry
bench --site <site> install-app edcon_foundry
bench --site <site> migrate
bench build --app edcon_foundry && bench restart
```
Installing creates the 22 roles, the custom fields on Sales Order (Item), Item, Batch, Purchase Receipt Item, Stock Entry, Delivery Note Item and Sales Invoice Item, the default operations and defects, and the Foundry Settings defaults.

## 3. Configure (in this order)
1. **Foundry Settings**: select the Company, then **Setup Foundry Defaults**. This creates the warehouse group *Foundry* with RM QC Hold, RM Store, RM Rejected, Melting Shop, Casting WIP, Finished Goods – Foundry, Rejected Castings, Scrap Yard, Sand Store and Reclaimed Sand Hold. It also creates the scrap and sand items and fills in the default accounts.
2. Review the accounts in settings:
   * *Melting Power/Fuel Account* must be an **Expenses Included In Valuation** account.
   * Metal loss, rejection loss and consumables can be separate expense accounts if you want them reported separately.
3. Set the **scrap valuation rate**, overhead per kg, testing cost per heat, tolerances, labour payment basis and contractor service item.
4. **Stock Settings**: keep *Allow Negative Stock* **off**. If you use batch fields directly, enable *Use Serial / Batch Fields*.
5. **Items**:
   * Raw materials: set *Foundry Material Type*, tick *Inward QC Mandatory*, choose a QC template, enable **Has Batch No** + *Automatically Create New Batch*. Stock UOM should be **Kg** (or set Weight Per Unit).
   * Castings: tick *Is Foundry Casting* and **Has Batch No**. The product specification does this automatically if the item has no stock yet.
6. **Foundry Metal Grades**, then **Furnaces**, **Test Equipment** (with calibration due dates), **QC Templates**, **Patterns**, **Product Specifications** (route + requirements) and **Labour Rates**.
7. **Users**: give each person only their roles (see the table below). The Foundry Administrator / Management Owner roles can override QC blocks; restrict them.
8. Print formats: set *Foundry Package Labels* as the default for Packing Entry and *Foundry Lot Tag* for Batch. Set up label printers (A4 two-up or 100×150 mm thermal).

| Role | Typical user |
|---|---|
| Raw Material QC Inspector | Lab – inward |
| Melting Operator / Furnace Supervisor | Furnace in-charge per shift |
| Heat QC Inspector | Spectro lab |
| Pouring Operator / Production Supervisor | Moulding & pouring |
| Grinding Supervisor / Labour Supervisor | Fettling shop |
| Visual QC Inspector / Final QC Manager | QA |
| QTM Testing Operator / Load Testing Inspector | Testing lab |
| Packing Operator / Dispatch Manager | Dispatch |
| Production Planner | PPC |
| Accounts Manager / Management Owner | Accounts / Owner |

## 4. Go-live checklist
- [ ] Test site restored from production backup; `run-tests --app edcon_foundry` passes
- [ ] Demo flow completed on the test site by each department (use `edcon_foundry.demo`)
- [ ] Settings: all warehouses, items and accounts filled; tolerances agreed with QA
- [ ] Opening RM stock imported per batch (`edcon_foundry.migration.import_opening_rm`)
- [ ] Opening WIP / FG: receive into Casting WIP / Finished Goods with batches carrying `fdy_heat` (use a dummy heat "OPENING")
- [ ] Patterns imported (`edcon_foundry.migration.import_patterns`) and physically tagged with QR
- [ ] Grades with real chemistry & mechanical limits signed off by QA
- [ ] Product specs for every running product (route, weights, tests)
- [ ] Labour rates approved by management
- [ ] Calibration dates for spectrometer, UTM and load press entered
- [ ] Users created with correct roles; override roles limited to 1–2 people
- [ ] Phones/tablets: open `/foundry`, allow camera, "Add to Home screen"
- [ ] Scheduler enabled (`bench --site <site> enable-scheduler`) for daily alerts
- [ ] Backups verified (below)

## 5. Backup & recovery
**Daily automated backup** (crontab of the frappe user):
```bash
0 2 * * * cd /home/frappe/frappe-bench && bench --site <site> backup --with-files --compress >> logs/backup.log 2>&1
```
Copy `sites/<site>/private/backups/*` off the server each day (S3 / NAS / rclone). Keep 30 daily and 12 monthly copies.

**Restore** (to a new or the same server):
```bash
bench --site <site> restore <db-backup.sql.gz> \
   --with-public-files <files.tar> --with-private-files <private-files.tar>
bench --site <site> migrate
bench restart
```
**Recovery test**: restore last night's backup on a test site every month and open a recent heat's traceability report.

**Before upgrades**: run `bench --site <site> backup --with-files`, then `bench update` and `bench --site <site> migrate`. App patches (in `patches.txt`) are idempotent.

## 6. Troubleshooting
| Message | Meaning / fix |
|---|---|
| "Please set … in Foundry Settings first" | Run *Setup Foundry Defaults* or fill the field |
| "Item … must have 'Has Batch No' enabled" | Turn on batch tracking for the casting / scrap item |
| "POURING BLOCKED" | Heat QC not approved, or no approved mould inspection |
| "Only N pcs are available for <operation>" | Previous step or its visual QC not done yet |
| "Final QC approval BLOCKED" | Look at the checklist lines in Pending / Failed |
| "Lot … is 'Blocked'" | Failed QTM or load test: resolve via NCR or retest |
| "Calibration … expired" | Update the Test Equipment record after calibration |

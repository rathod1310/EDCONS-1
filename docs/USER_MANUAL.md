# User Manual – by department

Everyone starts at **/foundry** (shop-floor home) or the **Foundry** workspace in the desk. The tiles are numbered in process order and show a count of what is waiting for you. On a phone, use **/foundry/scan**: scan a QR label or type the number.

---

## Sales (Sales Manager / Sales Executive)
1. **Sales Order → New**. For each line pick the item, **Marking A/B/C**, quantity and rate. Use a separate line for each marking.
2. Save. Grade, weight, pattern, method, tests and estimated cost fill in automatically (*Foundry Specification* section of the line). A warning appears if a rate is below estimated cost.
3. Submit. The message lists lines needing production. Tell planning, or use *Create → Foundry Work Orders*.
4. Track progress: *View → Foundry Work Orders* or the **Production Status** report.

## Pattern Department
* Register every pattern: **Pattern Register → New**. Set ownership to *Customer* for customer-supplied patterns.
* After a repair, add a row in *Maintenance History* with the cost and the condition after repair. A *Damaged* condition blocks the pattern automatically.
* Usage count rises with each shakeout. You get an alert at 90% of rated life.

## Production Planning (Production Planner)
1. **Production Plan → New → Get Pending Sales Orders**.
2. Adjust the plan quantity, pattern and machine/manual per line. Check the grade summary for RM shortage and the number of heats.
3. **Submit** to approve. Work orders are released.
4. To hold a work order: open it, *Status → Stop* (with a reason).

## Stores (Store Manager)
1. Make the **Purchase Receipt** as usual. QC items go to *RM QC Hold* automatically.
2. Do not move material out of QC Hold yourself; the inspection does it.
3. For rejected material, create the **Purchase Return** from the PR (stock is in *RM Rejected*).
4. Opening stock: see `edcon_foundry.migration.import_opening_rm`.

## Raw-Material QC Inspector
1. Tile **Inward QC Pending**, open the inspection.
2. Enter readings (chemistry from the MTC or your own test), the certificate reference, visual check and contamination.
3. Enter **Approved Qty**. Rejected quantity is filled in as the rest. Submit.
4. If readings fail but you must accept (e.g. a deviation approved by management), an override reason is required and logged.

## Melting (Melting Operator / Furnace Supervisor)
1. **New Heat**: furnace, grade, shift, operator, planned charge kg. Save.
2. Charge: click **Copy Mix from Last Heat** or **Suggest Approved RM Batches**, then type the **actual weighed kg** per batch. Save.
3. **Allocation**: *Suggest Open Work Orders of this Grade* fills the work orders this heat will feed.
4. **Start Melting**.
5. When tapping, click **Complete Melting (deduct RM)**, enter the molten kg, and record kWh and coke beforehand. Raw materials are now deducted.
6. Collect test bars (they are already registered: `HEAT-…-TB1`, `TB2`).
7. After all pouring: **Close Heat**. Enter residual kg (pigs) and slag/spill kg. If the system shows an unexplained variance, write the reason.

## Heat QC Inspector
1. Tile **Heat QC**, then *Record Heat QC* on the heat.
2. Enter spectrometer readings, temperature and slag. The system shows Within Spec / Out of Spec.
3. Decide **Approved / Rejected** and submit.
4. If rejected: the furnace adds alloys, then make a new Heat QC with the **Corrective Additions** filled in and test again.

## Pouring (Pouring Operator / Production Supervisor)
1. **Mould Inspection** per work order: tick every checklist line OK, enter moulds inspected, choose Approved, submit.
2. **Pouring Entry**: choose the heat (rows fill from allocation). Enter moulds, kg and temperature for each row, set the result, and tick *last pour* when finished. Submit.

## Shakeout / Casting (Production Supervisor)
1. **Shakeout / Castings**: choose heat, pouring entry and work order. Poured kg fills in.
2. Enter good and rejected counts, runner/riser kg, and the moulding workers. Submit.
3. Print the **Lot Tag** (Batch print) and stick it on the bin. Everyone downstream scans it.

## Fettling & finishing (Grinding Supervisor)
* Phone: scan the lot, then fill *Record operation output* (operation, input, OK, rejected, defect) and Save. Supervisor reviews and submits in the desk.
* Desk: **Operation Entry**. Pick the work order; lot and next operation are suggested. Add each worker with their pieces.
* The system will not let you process pieces that have not passed the previous step's mandatory visual QC.
* Heat treatment: enter actual temperature and holding time and attach the chart.
* Painting: enter coating µm and drying time, and add paint used under *Consumables*.

## Visual QC Inspector
* Scan the lot, then *Visual inspection*, or desk **Visual Inspection**.
* Choose the stage (after shakeout / after operation / final), the quantities, and each defect with location and photo. Submit.
* Rejects move to Rejected Castings automatically and an NCR opens.

## QTM Testing Operator
* Tile **Test Bars**, open the bar, then *Record QTM Result*. Requirements are loaded from the grade. Enter the readings and attach the report. Submit.
* If the test fails, the whole heat's lots are blocked and an NCR opens. Test a spare bar with **Retest Of** set to the failed result.

## Load Testing Inspector
* **Load Test**: pick the work order and lot. Required load and hold come from the spec. Enter the applied load, hold time and permanent set, and tick *crack* if seen. Submit.
* For a failure, retest with **Retest Of** after NCR disposition.

## Final QC Manager
1. **Final QC**: pick the work order and lot, then the quantity offered. The checklist builds itself.
2. Tick *marking verified* and *quantity verified*, enter the dimensional result, and attach the dimension report.
3. You cannot approve until every mandatory line shows *Complete*. Approved pieces go to Finished Goods.
4. **NCRs**: decide the disposition (Rework / Scrap / Concession / Return / Retest) and submit. Concession needs an override reason.

## Packing & Dispatch
1. **Packing Entry**: choose the Sales Order, then *Get QC-Approved Stock*. Edit quantities and package weights. Submit.
2. *Print QR Labels* and stick one on each package.
3. *Create → Delivery Note*, check it and submit. Then make the Sales Invoice from the DN.

## Labour Supervisor
* Tile **Approve Piece-Rate**: check the pieces and rate on each entry and submit (= approve).
* **Labour Statement** report: worker-wise, shift-wise or day-wise totals. Tick *Show Detail Lines* for the slip.
* Month end: **Labour Payment**. Choose Employee or Contractor and the dates, *Get Approved Unpaid Entries*, then Submit.

## Accounts
* Employee piece-rate: Additional Salary entries flow into the salary slip.
* Contractor piece-rate: draft Purchase Invoices. Check TDS/GST and submit.
* **Work Order Profitability** (group by customer or marking) and the **/foundry/reports** dashboard show margins. Metal cost already includes melting loss and energy; the GL is standard ERPNext stock accounting.

## Management / Owner
* **/foundry/reports**: KPIs, melting trend, rejection by defect, machine vs manual, customer and marking margin, pending QC.
* **Heat Traceability**: enter any heat to see charge batches → QC → tests → lots → customers → deliveries. Use it when a heat fails to see who is affected.
* **Foundry Override Log**: every override, with who, when and why.

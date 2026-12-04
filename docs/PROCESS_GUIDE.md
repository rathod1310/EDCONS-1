# EDCons Foundry – Process Guide

Principle: **enter information once, at its source**. Every later document fetches it from there: heat number, work order, product, marking, pattern, customer and grade.

```
Sales Order (A/B/C) ─► Production Plan ─► Foundry Work Orders (route + QC requirements from Product Spec)
Purchase Receipt ─► QC HOLD ─► RM Inspection ─► Approved RM Store ┐
                                                                   ▼
            Heat Register: charge (actual batches) ─► Complete Melting  ══ RM DEDUCTED HERE ══
                     │                                      ▼
                     │                              Molten Metal (batch = Heat No.)
                     ▼                                      ▼
          Test bars (auto)              Heat QC (spectro, temp) ─ fail → corrective alloy → re-test
                     ▼                                      ▼ approved
             QTM result                  Mould Inspection (per WO) ─► Pouring (kg, moulds, temp)
                     ▼                                      ▼
          heat Passed / Failed          Shakeout: good castings (lot HEAT-WO), runner/riser & reject scrap
                                                            ▼
           Shot blasting → Grinding → (Heat treatment) → Painting   [each: Operation Entry + piece-rate labour]
                         visual QC gates where the route says so
                                                            ▼
                   Load test (if required) ─► Final QC (auto checklist) ─► Finished Goods
                                                            ▼
                          Packing (QR labels) ─► Delivery Note ─► Sales Invoice
```

## 1. Masters to set up once

| Master | Holds |
|---|---|
| Foundry Metal Grade | Chemistry limits, pouring temperature range, mechanical test limits, whether QTM is mandatory, which scrap grades are compatible. A `Molten Metal – <grade>` item is created automatically. |
| Foundry Product Specification | Per item (optionally per customer and per marking): grade, casting weight, pour weight, default pattern, **route** (operations + visual QC after which ones), HT/QTM/load/paint requirements, load-test values, estimated cost. |
| Foundry Pattern Register | Ownership (customer/company), condition, status, rated life, maintenance and usage history. |
| Foundry Furnace Register | Capacity, power rate/kWh, coke rate, operating cost per hour. |
| Foundry QC Template | Inward inspection parameters per material type (pig iron and steel scrap are different). |
| Foundry Test Equipment | Spectrometer, UTM, load press, with calibration due dates. Expired equipment cannot be used. |
| Foundry Labour Rate Master | Piece rates by operation, optionally by product, marking, employee or contractor. The most specific rate wins. |
| Foundry Defect Master | Defect codes for rejection statistics. |

## 2. Sales Order

Pick the item and a **Marking (A/B/C)** on each line. Each line has its own rate, so A, B and C carry different prices and margins. On save the system fills grade, casting weight, pattern, method, HT/QTM/load/paint requirements and estimated cost from the product specification, and warns you if a line is priced below estimated cost. On submit it lists the lines that need production.

## 3. Planning

**Foundry Production Plan → Get Pending Sales Orders** lists every unplanned casting line, nets off approved finished stock, and checks the pattern. It builds a **grade-wise summary** with liquid metal needed, charge needed at the grade's expected yield, approved RM in store, and suggested number of heats at furnace capacity. Grades are never mixed.

**Submit = production approval.** Foundry Work Orders are created and released, linked to the sales order line. (Alternative: *Sales Order → Create → Foundry Work Orders*.)

## 4. Raw-material inward

Purchase Receipt items marked *Inward QC Mandatory* are **forced into the RM QC Hold warehouse**. A *Foundry RM Inspection* draft is created per line, with parameters from the QC template. The inspector enters readings and the approved and rejected quantities:

* approved quantity moves to the **RM Store**; the batch becomes *Approved*
* rejected quantity moves to **RM Rejected**; an NCR is raised and the store creates the Purchase Return

Material in QC Hold or Rejected cannot be consumed by any stock entry.

## 5. Heat (melting) – how raw material is deducted

1. **New Heat**: furnace, grade, shift, operator. A unique heat number `HEAT-2026-00001` is assigned and the test bars `HEAT-…-TB1/TB2` are created.
2. **Charge**: use *Suggest Approved RM Batches* (lists only approved batches and approved, compatible scrap) or *Copy Mix from Last Heat* (same % mix scaled to the planned charge, batches picked FIFO). Correct the figures to the **actual weighed kg**. Nothing is deducted yet.
3. **Start Melting**: records the start time. Only one heat can melt per furnace at a time.
4. **Complete Melting**: enter the actual molten (tapped) weight, kWh and coke. One `Repack` Stock Entry then:
   * **consumes each charge line** from the RM Store at its batch's valuation
   * **produces `Molten Metal – Grade` = actual molten kg**, batch = heat number
   * adds power, fuel and furnace-hour cost as *additional costs*

   The molten metal's cost per kg therefore includes the melting loss (charge − molten). Recovery % and melt loss are calculated. This step can only happen once per heat.

5. Heat status becomes **Heat QC Pending**.

## 6. Heat QC → pouring permission

The Heat QC loads the grade's element limits and temperature range. The inspector enters spectrometer values and the system evaluates them as Within Spec, Out of Spec or Incomplete. The inspector decides Approved or Rejected. Approving an out-of-spec heat needs an override role and a reason, which is logged.

*Rejected* blocks pouring. To correct, make a new Heat QC attempt with **corrective additions** (e.g. FeSi 4 kg): the alloy is consumed and added to the molten batch, and the earlier attempt is kept. **Approved** sets the heat to *Ready for Pouring*.

## 7. Mould inspection & pouring

For each work order to be poured from the heat, record a **Mould Inspection**: checklist from settings, sand moisture, hardness and pattern check. A blocked or damaged pattern cannot be approved.

**Pouring Entry** fetches the heat's allocated work orders. Enter moulds, kg and pouring temperature. Pouring is blocked when:

* the heat is not QC-approved
* there is no approved mould inspection for that heat and work order
* the work order grade differs from the heat grade
* the temperature is outside the grade range
* more kg is entered than is available in the furnace

On submit the molten kg moves to Casting WIP. Tick *last pour of the heat* on the final pour.

## 8. Shakeout / casting production

Select heat, pouring entry and work order. The poured kg for that work order is filled in automatically. Enter good and rejected castings and the runner/riser kg. One `Repack` creates:

* good castings in Casting WIP, lot `HEAT-…-FWO-…` (heat, work order, sales order and marking on the batch)
* runner/riser scrap and rejected-casting scrap (kg) in the Scrap Yard at the internal scrap rate, with batch = heat, *reuse pending*
* the **remaining metal value** goes to the good castings, which gives the actual metal cost per casting

A weight variance beyond tolerance must be explained. Pattern usage is recorded. Moulding piece-rate entries are created from the workers table.

## 9. Finishing route

Every operation (shot blasting, grinding, fettling, heat treatment, painting, machining) uses **one screen**, the Foundry Operation Entry. Pick the work order; lot and next operation are suggested. Enter input, OK, rejected and rework quantities, plus workers.

* You can only process what has finished the previous step **and** passed its mandatory visual QC.
* Rejects move to Rejected Castings and raise an NCR. Rework goes back into the same operation's queue.
* Heat treatment records actual temperature and holding time (mandatory). Painting records coating µm, drying time and paint/consumables (issued from stock and charged to the work order).
* Partial completion means several entries.

**Visual Inspection** is used after shakeout, after an operation, or at the final stage. Record pass, rework, hold and reject with defect, location and photo. Defect statistics trace back to the originating heat and operation.

## 10. Testing

* **QTM**: one result per test bar, with requirements from the grade. An expired UTM calibration blocks the test. A **fail blocks every casting lot of the heat** and raises an NCR. A retest is a new document pointing to the failed one; the failed result is never overwritten.
* **Load test**: only when the product or customer requires it. A failed lot is blocked plus NCR. A passing retest releases it.

## 11. Final QC

The checklist is **built automatically** from the product spec and customer requirements: traceability, heat chemistry approved, final visual inspection, QTM, load test, heat treatment, painting, dimensional check, marking verified, quantity verified, lot not blocked, no open NCR, customer inspection requirements. Approval is impossible while any mandatory line is Pending or Failed. Approved quantity moves to **Finished Goods**; rejected quantity moves to Rejected Castings.

## 12. Packing & dispatch

**Packing Entry → Get QC-Approved Stock** finds approved lots of that sales order. On submit, package numbers and QR labels are generated. **Create → Delivery Note** copies item, marking, lot, heat and package onto the DN rows. The DN cannot contain unapproved or blocked casting lots, or stock from outside Finished Goods. The Sales Invoice is made from the DN as usual.

## 13. Labour

Workers in Operation and Casting entries generate **Labour Production Entries** automatically. The rate comes from the rate master. Payable quantity is either *accepted* or *completed* pieces, depending on settings. The Labour Supervisor approves by submitting. **Labour Payment** collects approved, unpaid entries for a period:

* employees → **HRMS Additional Salary** (appears in the salary slip)
* contractors → **draft Purchase Invoice**

An entry can be paid once only; this is enforced in the database.

## 14. Heat close

**Close Heat** asks for residual metal (cast into pigs, which become a scrap batch for reuse) and the recorded slag/spill loss. The system compares these with the molten metal **actually still in stock** for the heat. Any **unexplained variance beyond tolerance** needs an override reason. It is never booked silently as normal loss.

## 15. Sand & scrap

* **Sand Recovery Entry**: used sand → reusable sand + iron particles + metal pieces. Reclaimed sand stays in *Reclaimed Sand Hold* (cannot be issued) until the sand test is approved.
* **Scrap Recovery Entry**: record new scrap with its source heat and grade, or **approve a scrap batch for reuse**, which moves it to the RM Store. Only approved scrap whose grade is compatible with the heat grade can be charged.

## 16. Costing

The Work Order actual cost is the sum of:

* metal (actual kg × the heat's cost per kg, which already includes charge, alloys, melting loss, power, fuel and furnace)
* minus scrap credit
* plus piece-rate labour, consumables (paint, wheels…), overhead per kg poured, and testing cost per heat shared by kg poured

This total ÷ approved pieces gives the actual cost per piece. Margin is calculated against the sales order line rate, so A, B and C each get their own margin. Reports: *Work Order Profitability* (group by customer, marking or product) and the dashboard.

## Rules enforced on the server

1. No consumption of unapproved RM (warehouse + batch status checks in Heat and in every Stock Entry).
2. No pouring before Heat QC approval.
3. No pouring without an approved mould inspection.
4. No mixing of grades (heat allocation, pouring, scrap compatibility).
5. Unique heat number per melt; raw materials deducted once.
6. Every lot carries heat and work order; every test bar carries its heat.
7. Failed QTM or load test blocks the lot (concession only through an NCR, logged).
8. Visual rejects and holds go through an NCR disposition.
9. Castings enter Finished Goods only through Final QC; Delivery Notes only accept approved lots.
10. No duplicate consumption or payment (idempotent entries, payment status guarded in SQL).
11. Inspection results are never overwritten: retests and QC attempts are new documents.
12. Every override records user, time and reason in the **Foundry Override Log**.
13. Partial production, partial packing and partial delivery are supported everywhere.

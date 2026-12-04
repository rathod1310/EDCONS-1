"""
Generator for all edcon_foundry DocType JSON files.

Run from the repo root:  python3 dev/gen_doctypes.py
It (re)writes <app>/foundry_management/doctype/<name>/<name>.json and creates
missing __init__.py / controller / js stubs.  Controllers that already exist are
never overwritten, so hand-written logic is safe.
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = "Foundry Management"
DT_DIR = os.path.join(ROOT, "edcon_foundry", "foundry_management", "doctype")
TS = "2026-12-04 12:00:00.000000"

# ---------------------------------------------------------------- roles
ADM = "Foundry Administrator"
OWN = "Management Owner"
SM = "Sales Manager"
SE = "Sales Executive"
PAT = "Pattern Department"
PP = "Production Planner"
STM = "Store Manager"
RMQ = "Raw Material QC Inspector"
MO = "Melting Operator"
FS = "Furnace Supervisor"
HQ = "Heat QC Inspector"
PO = "Pouring Operator"
PS = "Production Supervisor"
GS = "Grinding Supervisor"
LS = "Labour Supervisor"
QTM = "QTM Testing Operator"
LTI = "Load Testing Inspector"
VQ = "Visual QC Inspector"
FQM = "Final QC Manager"
PK = "Packing Operator"
DM = "Dispatch Manager"
AM = "Accounts Manager"

ALL_ROLES = [ADM, OWN, SM, SE, PAT, PP, STM, RMQ, MO, FS, HQ, PO, PS, GS, LS, QTM, LTI, VQ, FQM, PK, DM, AM]

MATERIAL_TYPES = "\nPig Iron\nSteel Scrap\nInternal Reusable Scrap\nFoundry Returns\nAlloy Material\nMetal Additive\nSand\nChemical Additive\nPaint\nConsumable\nOther"
MARKING = "\nA\nB\nC"
SHIFT = "\nA\nB\nC\nGeneral"
METHOD = "Machine\nManual"

# ---------------------------------------------------------------- helpers
_counter = {"n": 0}


def F(fieldname, fieldtype, label=None, options=None, **kw):
    d = {"fieldname": fieldname, "fieldtype": fieldtype}
    if label is not None:
        d["label"] = label
    if options is not None:
        d["options"] = options
    for k, v in kw.items():
        if isinstance(v, bool):
            v = 1 if v else 0
        d[k] = v
    return d


def S(label=None, **kw):
    _counter["n"] += 1
    slug = re.sub(r"[^a-z0-9]+", "_", (label or "section").lower()).strip("_")
    return F(f"sb_{slug}_{_counter['n']}", "Section Break", label, **kw)


def C(**kw):
    _counter["n"] += 1
    return F(f"cb_{_counter['n']}", "Column Break", **kw)


def L(fieldname, label, doctype, **kw):
    return F(fieldname, "Link", label, doctype, **kw)


def RO(fieldname, fieldtype, label, options=None, **kw):
    kw.setdefault("read_only", 1)
    kw.setdefault("no_copy", 1)
    return F(fieldname, fieldtype, label, options, **kw)


def perm(role, level):
    """level: r=read, w=read/write/create, d=+delete, s=+submit/cancel/amend"""
    p = {"role": role, "read": 1, "report": 1, "export": 1, "print": 1, "email": 1, "share": 1}
    if level in ("w", "d", "s", "sw"):
        p.update({"write": 1, "create": 1})
    if level == "d":
        p["delete"] = 1
    if level == "s":
        p.update({"submit": 1, "cancel": 1, "amend": 1})
    if level == "sw":  # can create drafts on submittable doc, not submit
        pass
    return p


DOCTYPES = []


def DT(name, fields, perms=None, autoname=None, submittable=False, istable=False, issingle=False,
       title_field=None, search_fields=None, track_changes=True, extra=None, list_fields=None, image_field=None):
    d = {
        "actions": [],
        "allow_rename": 0,
        "autoname": autoname,
        "creation": TS,
        "doctype": "DocType",
        "editable_grid": 1 if istable else 0,
        "engine": "InnoDB",
        "field_order": [],
        "fields": [],
        "index_web_pages_for_search": 0,
        "istable": 1 if istable else 0,
        "issingle": 1 if issingle else 0,
        "is_submittable": 1 if submittable else 0,
        "links": [],
        "modified": TS,
        "modified_by": "Administrator",
        "module": MODULE,
        "name": name,
        "owner": "Administrator",
        "permissions": [],
        "sort_field": "creation",
        "sort_order": "DESC",
        "states": [],
        "track_changes": 1 if (track_changes and not istable) else 0,
    }
    if title_field:
        d["title_field"] = title_field
        d["show_title_field_in_link"] = 0
    if search_fields:
        d["search_fields"] = search_fields
    if image_field:
        d["image_field"] = image_field
    if extra:
        d.update(extra)
    if autoname is None:
        d.pop("autoname")
    flist = list(fields)
    if submittable:
        flist.append(F("amended_from", "Link", "Amended From", name, read_only=1, no_copy=1, print_hide=1, search_index=1))
    lv = set(list_fields or [])
    for i, f in enumerate(flist):
        f = dict(f)
        if f["fieldname"] in lv:
            f["in_list_view"] = 1
        if istable and f.get("reqd") and "in_list_view" not in f and f["fieldtype"] not in ("Section Break", "Column Break"):
            f["in_list_view"] = 1
        d["fields"].append(f)
        d["field_order"].append(f["fieldname"])
    if not istable:
        d["permissions"] = [perm(r, lvl) for r, lvl in (perms or [(ADM, "d")])]
        if issingle:
            for p in d["permissions"]:
                for k in ("create", "delete", "submit", "cancel", "amend", "report", "export"):
                    p.pop(k, None)
    DOCTYPES.append(d)
    return d


# =====================================================================
#  CHILD TABLES
# =====================================================================
DT("Foundry Checklist Item", [
    F("check_point", "Data", "Check Point", reqd=1, columns=4),
    F("mandatory", "Check", "Mandatory", default="1", columns=1, in_list_view=1),
    F("result", "Select", "Result", "\nOK\nNot OK\nN/A", columns=2, in_list_view=1),
    F("remarks", "Data", "Remarks", columns=3, in_list_view=1),
], istable=True)

DT("Foundry QC Reading", [
    F("parameter", "Data", "Parameter / Element", reqd=1, columns=2),
    F("unit", "Data", "Unit", columns=1, in_list_view=1),
    F("min_value", "Float", "Min", precision="4", columns=1, in_list_view=1),
    F("max_value", "Float", "Max", precision="4", columns=1, in_list_view=1),
    F("mandatory", "Check", "Mandatory", default="1"),
    F("reading", "Float", "Actual Reading", precision="4", columns=2, in_list_view=1),
    F("observation", "Data", "Observation (visual / text)", columns=2, in_list_view=1),
    F("result", "Select", "Result", "\nPass\nFail\nNot Tested", read_only=1, columns=1, in_list_view=1),
], istable=True)

DT("Foundry Grade Element", [
    F("element", "Data", "Element (e.g. C, Si, Mn, S, P, Mg)", reqd=1),
    F("min_pct", "Float", "Min %", precision="4", in_list_view=1),
    F("max_pct", "Float", "Max %", precision="4", in_list_view=1),
    F("mandatory", "Check", "Mandatory", default="1", in_list_view=1),
], istable=True)

DT("Foundry Grade Test Parameter", [
    F("parameter", "Data", "Parameter (e.g. Tensile Strength)", reqd=1),
    F("unit", "Data", "Unit", in_list_view=1),
    F("min_value", "Float", "Min", in_list_view=1),
    F("max_value", "Float", "Max", in_list_view=1),
    F("mandatory", "Check", "Mandatory", default="1", in_list_view=1),
], istable=True)

DT("Foundry Compatible Grade", [
    L("metal_grade", "Compatible Metal Grade", "Foundry Metal Grade", reqd=1),
], istable=True)

DT("Foundry Inspection Parameter", [
    F("parameter", "Data", "Parameter", reqd=1),
    F("unit", "Data", "Unit", in_list_view=1),
    F("parameter_type", "Select", "Type", "Numeric\nVisual", default="Numeric", in_list_view=1),
    F("min_value", "Float", "Min", precision="4", in_list_view=1),
    F("max_value", "Float", "Max", precision="4", in_list_view=1),
    F("mandatory", "Check", "Mandatory", default="1", in_list_view=1),
], istable=True)

DT("Foundry Route Step", [
    L("operation", "Operation", "Foundry Operation Master", reqd=1, columns=3),
    L("workstation", "Workstation", "Workstation", columns=2, in_list_view=1),
    F("visual_qc_after", "Check", "Visual QC After", columns=2, in_list_view=1),
    F("mandatory", "Check", "Mandatory", default="1", columns=1, in_list_view=1),
], istable=True)

DT("Foundry Pattern Maintenance", [
    F("date", "Date", "Date", reqd=1),
    F("activity", "Select", "Activity", "Inspection\nRepair\nModification\nCleaning\nRe-Certification", reqd=1),
    F("done_by", "Data", "Done By", in_list_view=1),
    F("cost", "Currency", "Cost", in_list_view=1),
    F("condition_after", "Select", "Condition After", "\nGood\nFair\nNeeds Repair\nDamaged", in_list_view=1),
    F("remarks", "Data", "Remarks"),
], istable=True)

DT("Foundry Pattern Usage", [
    F("date", "Date", "Date", in_list_view=1, read_only=1),
    L("work_order", "Work Order", "Foundry Work Order", in_list_view=1, read_only=1),
    L("heat", "Heat", "Foundry Heat Register", in_list_view=1, read_only=1),
    F("moulds", "Int", "Moulds", in_list_view=1, read_only=1),
    F("reference", "Data", "Reference", read_only=1),
], istable=True)

DT("Foundry WO Pattern", [
    L("pattern", "Pattern", "Foundry Pattern Register", reqd=1),
    F("moulds_planned", "Int", "Moulds Planned", in_list_view=1),
    F("pattern_status", "Data", "Pattern Status", read_only=1, in_list_view=1),
], istable=True)

DT("Foundry WO Operation", [
    F("sequence", "Int", "Seq", read_only=1, columns=1, in_list_view=1),
    L("operation", "Operation", "Foundry Operation Master", reqd=1, columns=2),
    L("workstation", "Workstation", "Workstation", columns=1),
    F("visual_qc_after", "Check", "Visual QC After", read_only=1),
    F("input_qty", "Float", "Input Qty", read_only=1, columns=1, in_list_view=1),
    F("accepted_qty", "Float", "Accepted", read_only=1, columns=1, in_list_view=1),
    F("rejected_qty", "Float", "Rejected", read_only=1, columns=1, in_list_view=1),
    F("rework_qty", "Float", "Rework", read_only=1, columns=1, in_list_view=1),
    F("qc_passed_qty", "Float", "QC Passed", read_only=1, columns=1, in_list_view=1),
    F("available_qty", "Float", "Available to Process", read_only=1, columns=1, in_list_view=1),
    F("status", "Select", "Status", "Pending\nIn Progress\nCompleted", default="Pending", read_only=1),
], istable=True)

DT("Foundry Production Plan Item", [
    L("sales_order", "Sales Order", "Sales Order", reqd=1, columns=2),
    F("sales_order_item", "Data", "Sales Order Item", hidden=1, read_only=1),
    L("customer", "Customer", "Customer", read_only=1),
    L("item_code", "Item", "Item", reqd=1, columns=2),
    F("marking", "Select", "Marking", MARKING, columns=1, in_list_view=1),
    L("metal_grade", "Metal Grade", "Foundry Metal Grade", columns=1, in_list_view=1),
    F("production_method", "Select", "Method", METHOD, columns=1, in_list_view=1),
    L("product_spec", "Product Specification", "Foundry Product Specification"),
    L("pattern", "Pattern", "Foundry Pattern Register"),
    F("pattern_status", "Data", "Pattern Status", read_only=1),
    F("pending_qty", "Float", "Pending Qty", read_only=1, columns=1, in_list_view=1),
    F("fg_stock_qty", "Float", "FG Stock", read_only=1),
    F("planned_qty", "Float", "Plan Qty", columns=1, in_list_view=1),
    F("pour_weight_per_pc", "Float", "Pour Wt / Pc (kg)", read_only=1),
    F("total_metal_kg", "Float", "Metal Req. (kg)", read_only=1, columns=1, in_list_view=1),
    F("delivery_date", "Date", "Delivery Date", read_only=1),
    L("work_order", "Foundry Work Order", "Foundry Work Order", read_only=1, no_copy=1),
], istable=True)

DT("Foundry Plan Grade Summary", [
    L("metal_grade", "Metal Grade", "Foundry Metal Grade", in_list_view=1, read_only=1),
    F("total_metal_kg", "Float", "Liquid Metal Req. (kg)", in_list_view=1, read_only=1),
    F("required_charge_kg", "Float", "Charge Req. (kg)", in_list_view=1, read_only=1),
    F("approved_rm_kg", "Float", "Approved RM in Store (kg)", in_list_view=1, read_only=1),
    F("suggested_heats", "Int", "Suggested Heats", in_list_view=1, read_only=1),
    F("rm_status", "Data", "RM Status", in_list_view=1, read_only=1),
], istable=True)

DT("Foundry Heat Charge", [
    F("material_type", "Data", "Material Type", read_only=1, columns=1, in_list_view=1),
    L("item_code", "Material", "Item", reqd=1, columns=2),
    L("batch_no", "Batch", "Batch", columns=2, in_list_view=1),
    L("warehouse", "Source Warehouse", "Warehouse", reqd=1, columns=2),
    F("qty", "Float", "Qty (Stock UOM)", reqd=1, columns=1),
    L("uom", "UOM", "UOM", read_only=1),
    F("weight_kg", "Float", "Weight (kg)", read_only=1, columns=1, in_list_view=1),
    F("rate", "Currency", "Rate", read_only=1),
    F("amount", "Currency", "Amount", read_only=1, columns=1, in_list_view=1),
    F("batch_qc_status", "Data", "Batch QC", read_only=1),
], istable=True)

DT("Foundry Heat Allocation", [
    L("work_order", "Work Order", "Foundry Work Order", reqd=1, columns=2),
    L("sales_order", "Sales Order", "Sales Order", fetch_from="work_order.sales_order", read_only=1),
    L("item_code", "Product", "Item", fetch_from="work_order.item_code", read_only=1, columns=2, in_list_view=1),
    F("marking", "Data", "Marking", fetch_from="work_order.marking", read_only=1, columns=1, in_list_view=1),
    L("pattern", "Pattern", "Foundry Pattern Register", fetch_from="work_order.pattern", read_only=1),
    L("metal_grade", "Metal Grade", "Foundry Metal Grade", fetch_from="work_order.metal_grade", read_only=1),
    F("allocated_weight", "Float", "Allocated Wt (kg)", columns=1, in_list_view=1),
    F("moulds_planned", "Int", "Moulds Planned", columns=1, in_list_view=1),
    F("actual_pouring_weight", "Float", "Poured (kg)", read_only=1, no_copy=1, columns=1, in_list_view=1),
    F("moulds_poured", "Int", "Moulds Poured", read_only=1, no_copy=1, columns=1, in_list_view=1),
    F("actual_casting_qty", "Float", "Good Castings", read_only=1, no_copy=1, columns=1, in_list_view=1),
], istable=True)

DT("Foundry Heat Correction", [
    L("item_code", "Alloy / Additive", "Item", reqd=1),
    L("batch_no", "Batch", "Batch", in_list_view=1),
    L("warehouse", "Source Warehouse", "Warehouse", reqd=1),
    F("qty", "Float", "Qty (Stock UOM)", reqd=1),
    F("weight_kg", "Float", "Weight (kg)", read_only=1, in_list_view=1),
    F("purpose", "Data", "Purpose (e.g. raise Si)", in_list_view=1),
], istable=True)

DT("Foundry Pouring Detail", [
    L("work_order", "Work Order", "Foundry Work Order", reqd=1, columns=2),
    L("item_code", "Product", "Item", fetch_from="work_order.item_code", read_only=1, columns=2, in_list_view=1),
    F("marking", "Data", "Marking", fetch_from="work_order.marking", read_only=1, columns=1, in_list_view=1),
    L("pattern", "Pattern", "Foundry Pattern Register", fetch_from="work_order.pattern", fetch_if_empty=1),
    F("mould_numbers", "Data", "Mould Nos."),
    F("moulds_poured", "Int", "Moulds Poured", reqd=1, columns=1),
    F("pour_weight", "Float", "Pour Weight (kg)", reqd=1, columns=1),
    F("pour_temperature", "Float", "Pour Temp (°C)", columns=1, in_list_view=1),
    F("pour_time", "Time", "Pour Time"),
    F("defects", "Data", "Pouring Defects / Abnormality"),
    L("mould_inspection", "Mould Inspection", "Foundry Mould Inspection", read_only=1),
], istable=True)

DT("Foundry Worker Output", [
    F("worker_type", "Select", "Worker Type", "Employee\nContractor", default="Employee", columns=1, in_list_view=1),
    L("employee", "Employee", "Employee", columns=2, in_list_view=1, depends_on="eval:doc.worker_type=='Employee'"),
    L("contractor", "Contractor", "Supplier", columns=2, in_list_view=1, depends_on="eval:doc.worker_type=='Contractor'"),
    F("worker_name", "Data", "Worker Name", columns=2),
    F("completed_qty", "Float", "Completed", reqd=1, columns=1),
    F("accepted_qty", "Float", "Accepted", columns=1, in_list_view=1),
    F("rejected_qty", "Float", "Rejected", columns=1, in_list_view=1),
    L("labour_entry", "Labour Entry", "Foundry Labour Production Entry", read_only=1, no_copy=1),
], istable=True)

DT("Foundry Consumable", [
    L("item_code", "Item", "Item", reqd=1),
    L("batch_no", "Batch", "Batch"),
    L("warehouse", "Warehouse", "Warehouse", reqd=1),
    F("qty", "Float", "Qty", reqd=1),
    L("uom", "UOM", "UOM", read_only=1, in_list_view=1),
], istable=True)

DT("Foundry Defect Detail", [
    L("defect", "Defect", "Foundry Defect Master", reqd=1, columns=2),
    F("defect_category", "Data", "Category", fetch_from="defect.category", read_only=1, columns=1, in_list_view=1),
    F("location", "Data", "Defect Location", columns=2, in_list_view=1),
    F("qty", "Float", "Qty", reqd=1, columns=1),
    F("disposition", "Select", "Disposition", "Reject\nRework\nHold", default="Reject", columns=1, in_list_view=1),
    F("photo", "Attach Image", "Photo", columns=2, in_list_view=1),
    F("remarks", "Data", "Remarks"),
], istable=True)

DT("Foundry Final QC Check", [
    F("requirement", "Data", "Requirement", read_only=1, in_list_view=1, columns=3),
    F("mandatory", "Check", "Mandatory", read_only=1, in_list_view=1, columns=1),
    F("status", "Select", "Status", "Pending\nComplete\nFailed\nNot Applicable", read_only=1, in_list_view=1, columns=2),
    F("reference", "Data", "Evidence / Reference", read_only=1, in_list_view=1, columns=4),
], istable=True)

DT("Foundry Labour Payment Item", [
    L("labour_entry", "Labour Entry", "Foundry Labour Production Entry", reqd=1),
    F("worker", "Data", "Worker", read_only=1, in_list_view=1),
    L("employee", "Employee", "Employee", read_only=1),
    L("contractor", "Contractor", "Supplier", read_only=1),
    F("operation", "Data", "Operation", read_only=1, in_list_view=1),
    F("qty", "Float", "Payable Qty", read_only=1, in_list_view=1),
    F("amount", "Currency", "Amount", read_only=1, in_list_view=1),
], istable=True)

DT("Foundry Packing Item", [
    L("work_order", "Work Order", "Foundry Work Order", columns=2),
    L("item_code", "Product", "Item", reqd=1, columns=2),
    F("marking", "Data", "Marking", read_only=1, columns=1, in_list_view=1),
    L("batch_no", "Batch", "Batch", reqd=1, columns=2),
    F("heat", "Data", "Heat No.", read_only=1, columns=1, in_list_view=1),
    F("so_detail", "Data", "SO Detail", hidden=1, read_only=1),
    L("warehouse", "Warehouse", "Warehouse", read_only=1),
    F("qty", "Float", "Qty", reqd=1, columns=1),
    F("package_weight", "Float", "Pkg Weight (kg)", columns=1, in_list_view=1),
    F("package_no", "Data", "Package No.", read_only=1, no_copy=1, columns=1, in_list_view=1),
], istable=True)

# =====================================================================
#  MASTERS
# =====================================================================
DT("Foundry Settings", [
    L("company", "Company", "Company", reqd=1),
    F("setup_note", "HTML", "Setup Note", options="<p class='text-muted'>Run <b>Setup Foundry Defaults</b> (button above) once to create warehouses, scrap / sand items and roles for this company.</p>"),
    S("Warehouses"),
    L("wh_rm_qc_hold", "RM QC Hold Warehouse", "Warehouse"),
    L("wh_rm_store", "Approved RM Store", "Warehouse"),
    L("wh_rm_rejected", "RM Rejected / Supplier Return", "Warehouse"),
    L("wh_melting", "Melting Shop (Molten Metal)", "Warehouse"),
    C(),
    L("wh_casting_wip", "Casting WIP (Fettling Shop)", "Warehouse"),
    L("wh_finished_goods", "Finished Goods (QC Approved)", "Warehouse"),
    L("wh_rejected_castings", "Rejected Castings", "Warehouse"),
    C(),
    L("wh_scrap_yard", "Scrap Yard (awaiting reuse approval)", "Warehouse"),
    L("wh_sand_store", "Moulding Sand Store", "Warehouse"),
    L("wh_reclaimed_sand", "Reclaimed Sand (QC Hold)", "Warehouse"),
    S("System Items"),
    L("molten_item_group", "Molten Metal Item Group", "Item Group"),
    L("item_runner_riser_scrap", "Runner & Riser Scrap Item", "Item"),
    L("item_rejected_casting_scrap", "Rejected Casting Scrap Item", "Item"),
    C(),
    L("item_furnace_residual", "Furnace Residual / Pig Item", "Item"),
    L("item_iron_particles", "Iron Particles Item", "Item"),
    L("item_used_sand", "Moulding Sand Item", "Item"),
    L("item_reclaimed_sand", "Reclaimed Sand Item", "Item"),
    S("Valuation & Accounts"),
    F("scrap_valuation_rate", "Currency", "Internal Scrap Valuation Rate (per kg)", default="25"),
    F("overhead_rate_per_kg", "Currency", "Production Overhead per kg Poured"),
    F("testing_cost_per_heat", "Currency", "Quality Testing Cost per Heat"),
    C(),
    L("melting_cost_account", "Melting Power/Fuel Account (Expenses Included in Valuation)", "Account"),
    L("metal_loss_account", "Metal Loss / Write-off Account", "Account"),
    L("rejection_loss_account", "Rejection Loss Account", "Account"),
    L("consumption_account", "Consumables Expense Account", "Account"),
    L("cost_center", "Cost Center", "Cost Center"),
    S("Quality Rules"),
    F("auto_place_rm_on_hold", "Check", "Auto-place inward RM in QC Hold Warehouse", default="1"),
    F("mandatory_mould_inspection", "Check", "Mould Inspection mandatory before pouring", default="1"),
    F("block_pour_temp_out_of_range", "Check", "Block pouring when temperature is out of grade range", default="1"),
    C(),
    F("test_bars_per_heat", "Int", "Test Bars auto-created per Heat", default="2"),
    F("metal_balance_tolerance_pct", "Float", "Metal Balance Tolerance %", default="1"),
    F("casting_weight_tolerance_pct", "Float", "Shakeout Weight Tolerance %", default="3"),
    S("Default Mould Inspection Checklist"),
    F("mould_checklist", "Table", "Mould Checklist", "Foundry Checklist Item"),
    S("Labour & Payroll"),
    F("labour_payment_basis", "Select", "Pay Piece Rate On", "Accepted Qty\nCompleted Qty", default="Accepted Qty"),
    F("labour_salary_component", "Data", "Salary Component for Piece Rate (HRMS)", default="Piece Rate Earnings"),
    C(),
    L("contractor_service_item", "Contractor Service Item", "Item"),
    L("contractor_expense_account", "Contractor Expense Account", "Account"),
    S("Overrides"),
    L("override_role", "Role allowed to Override QC Blocks", "Role"),
], perms=[(ADM, "w"), (OWN, "r"), (PP, "r"), (STM, "r"), (AM, "r")], issingle=True)

DT("Foundry Metal Grade", [
    F("grade_name", "Data", "Grade Name / Code", reqd=1, unique=1, bold=1),
    F("standard", "Data", "Standard (e.g. IS 210 FG 260 / IS 1865 SG 500/7)"),
    F("metal_type", "Select", "Metal Type", "Grey Cast Iron\nDuctile Iron (SG)\nSteel\nAlloy Cast Iron\nAlloy Ductile Iron\nOther", default="Grey Cast Iron"),
    C(),
    RO("molten_item", "Link", "Molten Metal Item (auto)", "Item"),
    F("expected_yield_pct", "Float", "Expected Melt Recovery %", default="94"),
    F("enabled", "Check", "Enabled", default="1"),
    S("Temperature"),
    F("min_pour_temp", "Float", "Min Pouring Temp (°C)"),
    C(),
    F("max_pour_temp", "Float", "Max Pouring Temp (°C)"),
    S("Chemical Composition Limits"),
    F("chemistry", "Table", "Chemistry", "Foundry Grade Element"),
    S("Mechanical (QTM) Requirements"),
    F("qtm_required", "Check", "QTM Testing Mandatory for this Grade"),
    F("mechanical", "Table", "Mechanical Parameters", "Foundry Grade Test Parameter"),
    S("Scrap Compatibility"),
    F("compatible_grades", "Table", "Scrap from these grades may be charged", "Foundry Compatible Grade"),
], perms=[(ADM, "d"), (FS, "w"), (OWN, "r"), (PP, "r"), (HQ, "r"), (QTM, "r"), (MO, "r"), (SM, "r"), (SE, "r"), (FQM, "r")],
    autoname="field:grade_name", search_fields="standard,metal_type", list_fields=["standard", "metal_type"])

DT("Foundry Product Specification", [
    L("item_code", "Product (Item)", "Item", reqd=1, bold=1),
    F("item_name", "Data", "Item Name", fetch_from="item_code.item_name", read_only=1),
    L("customer", "Customer (blank = all)", "Customer"),
    F("marking", "Select", "Marking (blank = all)", MARKING),
    C(),
    L("metal_grade", "Metal Grade", "Foundry Metal Grade", reqd=1),
    L("product_category", "Product Category", "Item Group", fetch_from="item_code.item_group", fetch_if_empty=1),
    F("drawing_no", "Data", "Drawing No."),
    F("drawing_revision", "Data", "Drawing Revision"),
    F("enabled", "Check", "Enabled", default="1"),
    S("Weights & Method"),
    F("casting_weight", "Float", "Finished Casting Weight (kg/pc)", reqd=1),
    F("pour_weight", "Float", "Pour Weight incl. Runner/Riser (kg/pc)", reqd=1),
    C(),
    F("default_method", "Select", "Default Production Method", METHOD, default="Machine"),
    L("default_pattern", "Default Pattern", "Foundry Pattern Register"),
    F("estimated_cost_per_pc", "Currency", "Estimated Cost / Pc"),
    S("Process Route (after shakeout)"),
    F("visual_after_shakeout", "Check", "Visual Inspection mandatory after Shakeout", default="1"),
    F("route", "Table", "Route", "Foundry Route Step"),
    S("Quality Requirements"),
    F("req_heat_treatment", "Check", "Heat Treatment Required"),
    F("req_qtm", "Check", "QTM / Mechanical Test Required"),
    F("req_load_test", "Check", "Load Test Required"),
    F("req_painting", "Check", "Painting Required"),
    F("req_dimensional", "Check", "Dimensional Check Required", default="1"),
    C(),
    F("special_requirements", "Small Text", "Special Quality Requirements"),
    F("customer_inspection", "Small Text", "Customer Inspection Requirements"),
    S("Load Test Specification", depends_on="req_load_test"),
    F("load_required_kn", "Float", "Test Load (kN)"),
    F("load_hold_seconds", "Int", "Hold Duration (sec)", default="30"),
    C(),
    F("max_deflection_mm", "Float", "Max Permanent Set / Deflection (mm)"),
    F("load_test_sample_size", "Int", "Samples per Lot", default="1"),
    S("Heat Treatment Specification", depends_on="req_heat_treatment"),
    F("ht_type", "Data", "Treatment Type (e.g. Annealing)"),
    F("ht_temperature", "Float", "Temperature (°C)"),
    C(),
    F("ht_hold_minutes", "Int", "Holding Time (min)"),
    F("ht_cooling_method", "Data", "Cooling Method"),
    S("Painting Specification", depends_on="req_painting"),
    F("paint_type", "Data", "Paint Type (e.g. Black Bitumen)"),
    F("paint_colour", "Data", "Colour"),
    C(),
    F("coating_microns", "Float", "Coating Thickness (µm)"),
], perms=[(ADM, "d"), (PP, "w"), (SM, "w"), (PAT, "r"), (OWN, "r"), (SE, "r"), (FQM, "r"), (PS, "r")],
    autoname="FPS-.#####", title_field="item_code", search_fields="item_code,customer,metal_grade",
    list_fields=["item_code", "customer", "marking", "metal_grade"])

DT("Foundry Operation Master", [
    F("operation_name", "Data", "Operation", reqd=1, unique=1),
    F("operation_type", "Select", "Type", "Moulding\nCore Making\nShot Blasting\nGrinding\nFettling\nSurface Cleaning\nHeat Treatment\nPainting\nMachining\nOther", reqd=1),
    C(),
    L("default_workstation", "Default Workstation", "Workstation"),
    F("piece_rate_applicable", "Check", "Piece Rate Applicable", default="1"),
    F("description", "Small Text", "Description"),
], perms=[(ADM, "d"), (PP, "w"), (OWN, "r"), (PS, "r"), (GS, "r"), (LS, "r")],
    autoname="field:operation_name", list_fields=["operation_type"])

DT("Foundry Pattern Register", [
    F("pattern_id", "Data", "Pattern ID", reqd=1, unique=1, bold=1),
    F("pattern_name", "Data", "Pattern Name", reqd=1),
    L("customer", "Customer", "Customer"),
    L("item_code", "Product", "Item"),
    F("marking", "Select", "Marking", MARKING),
    C(),
    F("ownership", "Select", "Ownership", "Company\nCustomer", reqd=1, default="Company"),
    F("pattern_type", "Select", "Pattern Type", "Wooden\nMetal\nResin\nPolystyrene\nMatch Plate\nOther"),
    F("cavities", "Int", "Castings per Mould", default="1"),
    F("status", "Select", "Status", "Active\nUnder Repair\nBlocked\nRetired", default="Active", bold=1),
    F("condition", "Select", "Condition", "Good\nFair\nNeeds Repair\nDamaged", default="Good"),
    S("Drawing & Development"),
    F("drawing_reference", "Data", "Drawing Reference"),
    F("drawing_revision", "Data", "Drawing Revision"),
    F("received_date", "Date", "Pattern Received Date", depends_on="eval:doc.ownership=='Customer'"),
    C(),
    F("development_date", "Date", "Development Date"),
    F("development_cost", "Currency", "Development Cost"),
    F("pattern_weight", "Float", "Pattern Weight (kg)"),
    F("location", "Data", "Storage Location"),
    S("Life & Usage"),
    F("max_life_moulds", "Int", "Rated Life (moulds, 0 = no limit)"),
    RO("usage_count", "Int", "Moulds Made (usage count)"),
    RO("last_used_date", "Date", "Last Used"),
    C(),
    RO("maintenance_cost", "Currency", "Total Maintenance Cost"),
    F("image", "Attach Image", "Photograph"),
    S("Maintenance History"),
    F("maintenance", "Table", "Maintenance", "Foundry Pattern Maintenance"),
    S("Usage Log", collapsible=1),
    F("usage", "Table", "Usage", "Foundry Pattern Usage", read_only=1),
], perms=[(ADM, "d"), (PAT, "w"), (PP, "r"), (PS, "r"), (MO, "r"), (OWN, "r"), (SM, "r"), (SE, "r")],
    autoname="field:pattern_id", title_field="pattern_name", search_fields="pattern_name,item_code,customer",
    image_field="image", list_fields=["pattern_name", "item_code", "ownership", "status"])

DT("Foundry Furnace Register", [
    F("furnace_name", "Data", "Furnace", reqd=1, unique=1),
    F("furnace_type", "Select", "Type", "Induction\nCupola\nArc\nOther", reqd=1),
    F("capacity_kg", "Float", "Capacity per Heat (kg)", reqd=1),
    C(),
    F("power_rate_per_kwh", "Currency", "Power Rate per kWh"),
    F("fuel_rate_per_kg", "Currency", "Coke / Fuel Rate per kg"),
    F("operating_cost_per_hour", "Currency", "Other Operating Cost per Hour"),
    F("status", "Select", "Status", "Active\nUnder Maintenance\nInactive", default="Active"),
], perms=[(ADM, "d"), (FS, "w"), (MO, "r"), (PP, "r"), (OWN, "r")],
    autoname="field:furnace_name", list_fields=["furnace_type", "capacity_kg", "status"])

DT("Foundry Test Equipment", [
    F("equipment_name", "Data", "Equipment", reqd=1, unique=1),
    F("equipment_type", "Select", "Type", "Spectrometer\nUTM (QTM)\nLoad Testing Machine\nHardness Tester\nPyrometer\nSand Tester\nOther", reqd=1),
    C(),
    F("calibration_date", "Date", "Last Calibration"),
    F("calibration_due_date", "Date", "Calibration Due", reqd=1),
    F("certificate", "Attach", "Calibration Certificate"),
    F("status", "Select", "Status", "Active\nOut of Service", default="Active"),
], perms=[(ADM, "d"), (FQM, "w"), (HQ, "r"), (QTM, "r"), (LTI, "r"), (OWN, "r")],
    autoname="field:equipment_name", list_fields=["equipment_type", "calibration_due_date", "status"])

DT("Foundry QC Template", [
    F("template_name", "Data", "Template Name", reqd=1, unique=1),
    F("material_type", "Select", "Material Type", MATERIAL_TYPES),
    L("item_group", "Item Group (optional)", "Item Group"),
    C(),
    F("require_certificate", "Check", "Supplier Certificate Mandatory"),
    F("require_chemistry", "Check", "Chemical Composition Mandatory"),
    S("Parameters"),
    F("parameters", "Table", "Parameters", "Foundry Inspection Parameter"),
], perms=[(ADM, "d"), (FQM, "w"), (RMQ, "r"), (OWN, "r")],
    autoname="field:template_name", list_fields=["material_type", "item_group"])

DT("Foundry Labour Rate Master", [
    L("operation", "Operation", "Foundry Operation Master", reqd=1),
    L("item_code", "Product (blank = any)", "Item"),
    F("marking", "Select", "Marking (blank = any)", MARKING),
    C(),
    L("employee", "Employee (blank = any)", "Employee"),
    L("contractor", "Contractor (blank = any)", "Supplier"),
    S(),
    F("rate_per_pc", "Currency", "Rate per Pc", reqd=1, bold=1),
    C(),
    F("valid_from", "Date", "Valid From", default="Today"),
    F("enabled", "Check", "Enabled", default="1"),
], perms=[(ADM, "d"), (LS, "w"), (AM, "w"), (OWN, "r"), (GS, "r")],
    autoname="FLR-.#####", title_field="operation", list_fields=["operation", "item_code", "employee", "contractor", "rate_per_pc"])

DT("Foundry Defect Master", [
    F("defect_code", "Data", "Defect Code", reqd=1, unique=1),
    F("defect_name", "Data", "Defect Name", reqd=1),
    F("category", "Select", "Category", "Surface\nInternal\nDimensional\nMetallurgical\nMoulding\nFinishing\nPaint\nOther"),
    C(),
    F("probable_cause", "Small Text", "Probable Cause"),
    F("description", "Small Text", "Description"),
], perms=[(ADM, "d"), (FQM, "w"), (VQ, "r"), (OWN, "r"), (PS, "r")],
    autoname="field:defect_code", title_field="defect_name", list_fields=["defect_name", "category"])

# =====================================================================
#  TRANSACTIONS
# =====================================================================
DT("Foundry RM Inspection", [
    L("purchase_receipt", "Purchase Receipt", "Purchase Receipt", read_only=1),
    F("pr_item", "Data", "PR Item Row", hidden=1, read_only=1),
    L("supplier", "Supplier", "Supplier", read_only=1),
    L("company", "Company", "Company", read_only=1),
    C(),
    F("inspection_date", "Date", "Inspection Date", default="Today", reqd=1),
    L("inspector", "Inspector", "User", default="__user"),
    F("status", "Select", "Status", "QC Pending\nApproved\nPartially Approved\nRejected", default="QC Pending", read_only=1, no_copy=1, bold=1),
    S("Material"),
    L("item_code", "Material Item", "Item", read_only=1),
    F("item_name", "Data", "Item Name", fetch_from="item_code.item_name", read_only=1),
    F("material_type", "Data", "Material Type", read_only=1),
    L("batch_no", "Internal Batch", "Batch", read_only=1),
    F("supplier_batch_no", "Data", "Supplier Batch / Heat No."),
    C(),
    F("received_qty", "Float", "Received Qty", read_only=1),
    L("uom", "UOM", "UOM", read_only=1),
    F("actual_weight", "Float", "Actual Weighed (kg)"),
    L("hold_warehouse", "Held In", "Warehouse", read_only=1),
    S("Inspection"),
    L("template", "QC Template", "Foundry QC Template"),
    F("sample_no", "Data", "Sample No."),
    F("certificate_reference", "Data", "Supplier Certificate Ref."),
    F("certificate", "Attach", "Certificate"),
    C(),
    F("visual_inspection", "Select", "Visual Inspection", "\nOK\nNot OK"),
    F("contamination", "Select", "Contamination", "\nNone\nMinor\nMajor"),
    F("material_condition", "Data", "Material Condition"),
    F("readings", "Table", "Readings (chemistry / parameters)", "Foundry QC Reading"),
    S("Decision"),
    F("approved_qty", "Float", "Approved Qty", bold=1),
    F("rejected_qty", "Float", "Rejected Qty"),
    C(),
    F("remarks", "Small Text", "Remarks"),
    RO("stock_entry", "Link", "Release Stock Entry", "Stock Entry"),
], perms=[(ADM, "s"), (RMQ, "s"), (STM, "w"), (FQM, "s"), (OWN, "r")],
    autoname="RMQC-.YY.-.#####", submittable=True, title_field="item_code",
    list_fields=["item_code", "batch_no", "received_qty", "status"])

DT("Foundry Work Order", [
    L("company", "Company", "Company", reqd=1),
    L("sales_order", "Sales Order", "Sales Order"),
    F("sales_order_item", "Data", "SO Item Row", hidden=1, read_only=1),
    L("customer", "Customer", "Customer", fetch_from="sales_order.customer", fetch_if_empty=1),
    L("production_plan", "Production Plan", "Foundry Production Plan", read_only=1),
    C(),
    F("status", "Select", "Status", "Draft\nNot Started\nIn Progress\nCompleted\nStopped\nCancelled", default="Draft", read_only=1, no_copy=1, bold=1),
    F("priority", "Select", "Priority", "Normal\nHigh\nUrgent", default="Normal"),
    F("planned_start_date", "Date", "Planned Start"),
    F("target_date", "Date", "Target Completion"),
    S("Product"),
    L("item_code", "Product", "Item", reqd=1),
    F("item_name", "Data", "Item Name", fetch_from="item_code.item_name", read_only=1),
    F("marking", "Select", "Marking", MARKING, bold=1),
    F("qty", "Float", "Qty to Produce", reqd=1, bold=1),
    C(),
    L("product_spec", "Product Specification", "Foundry Product Specification"),
    L("metal_grade", "Metal Grade", "Foundry Metal Grade", reqd=1),
    F("production_method", "Select", "Production Method", METHOD, reqd=1, default="Machine"),
    F("casting_weight", "Float", "Casting Wt / Pc (kg)"),
    F("pour_weight_per_pc", "Float", "Pour Wt / Pc (kg)"),
    S("Pattern"),
    L("pattern", "Primary Pattern", "Foundry Pattern Register"),
    F("pattern_status", "Data", "Pattern Status", read_only=1),
    C(),
    F("additional_patterns", "Table", "Additional Patterns (Manual moulding)", "Foundry WO Pattern"),
    S("Requirements"),
    F("req_heat_treatment", "Check", "Heat Treatment"),
    F("req_qtm", "Check", "QTM Test"),
    F("req_load_test", "Check", "Load Test"),
    C(),
    F("req_painting", "Check", "Painting"),
    F("req_dimensional", "Check", "Dimensional Check", default="1"),
    F("visual_after_shakeout", "Check", "Visual QC after Shakeout", default="1"),
    S("Operations"),
    F("operations", "Table", "Operations", "Foundry WO Operation"),
    S("Progress"),
    RO("moulds_poured", "Int", "Moulds Poured"),
    RO("poured_weight", "Float", "Metal Poured (kg)"),
    RO("cast_good_qty", "Float", "Good Castings (Shakeout)"),
    RO("cast_rejected_qty", "Float", "Rejected at Shakeout"),
    C(),
    RO("shakeout_qc_passed_qty", "Float", "Passed Shakeout Visual QC"),
    RO("process_rejected_qty", "Float", "Rejected in Process"),
    RO("final_approved_qty", "Float", "Final QC Approved", bold=1),
    RO("final_rejected_qty", "Float", "Final QC Rejected"),
    C(),
    RO("packed_qty", "Float", "Packed"),
    RO("delivered_qty", "Float", "Delivered"),
    RO("pending_qty", "Float", "Balance to Produce", bold=1),
    S("Costing", collapsible=1),
    RO("selling_rate", "Currency", "Selling Rate / Pc"),
    F("estimated_cost_per_pc", "Currency", "Estimated Cost / Pc"),
    RO("metal_cost", "Currency", "Metal Cost (actual kg × heat rate)"),
    RO("scrap_credit", "Currency", "Scrap Credit"),
    RO("consumable_cost", "Currency", "Consumables (paint etc.)"),
    C(),
    RO("labour_cost", "Currency", "Piece-rate Labour"),
    RO("overhead_cost", "Currency", "Overhead + Testing"),
    RO("rejection_cost", "Currency", "Rejection Cost (in metal cost)"),
    RO("total_actual_cost", "Currency", "Total Actual Cost", bold=1),
    C(),
    RO("actual_cost_per_pc", "Currency", "Actual Cost / Good Pc", bold=1),
    RO("margin_per_pc", "Currency", "Margin / Pc"),
    RO("margin_pct", "Percent", "Margin %"),
], perms=[(ADM, "s"), (PP, "s"), (PS, "w"), (OWN, "r"), (SM, "r"), (SE, "r"), (MO, "r"), (FS, "r"), (PO, "r"), (GS, "r"),
          (VQ, "r"), (FQM, "r"), (PK, "r"), (DM, "r"), (AM, "r"), (LS, "r"), (LTI, "r"), (PAT, "r")],
    autoname="FWO-.YY.-.#####", submittable=True, title_field="item_code",
    search_fields="item_code,customer,sales_order,marking",
    list_fields=["item_code", "marking", "qty", "customer", "status"])

DT("Foundry Production Plan", [
    L("company", "Company", "Company", reqd=1),
    F("posting_date", "Date", "Plan Date", default="Today", reqd=1),
    F("status", "Select", "Status", "Draft\nApproved\nCancelled", default="Draft", read_only=1, no_copy=1),
    C(),
    F("from_date", "Date", "Delivery From"),
    F("to_date", "Date", "Delivery To"),
    L("customer", "Customer", "Customer"),
    L("metal_grade", "Metal Grade", "Foundry Metal Grade"),
    F("get_items", "Button", "Get Pending Sales Orders"),
    S("Items to Produce"),
    F("items", "Table", "Items", "Foundry Production Plan Item"),
    S("Grade-wise Heat Plan (never mixes grades)"),
    F("grade_summary", "Table", "Grade Summary", "Foundry Plan Grade Summary"),
    F("remarks", "Small Text", "Remarks"),
], perms=[(ADM, "s"), (PP, "s"), (OWN, "r"), (PS, "r"), (SM, "r")],
    autoname="FPP-.YY.-.#####", submittable=True, list_fields=["posting_date", "status"])

DT("Foundry Heat Register", [
    L("company", "Company", "Company", reqd=1),
    F("production_date", "Date", "Production Date", default="Today", reqd=1),
    F("shift", "Select", "Shift", SHIFT),
    F("status", "Select", "Status",
      "Draft\nCharge Prepared\nMelting In Progress\nMelting Completed\nHeat QC Pending\nHeat QC Rejected\nReady for Pouring\nPouring In Progress\nPouring Completed\nClosed",
      default="Draft", read_only=1, no_copy=1, bold=1, in_standard_filter=1),
    C(),
    L("furnace", "Furnace", "Foundry Furnace Register", reqd=1),
    F("furnace_type", "Data", "Furnace Type", fetch_from="furnace.furnace_type", read_only=1),
    L("furnace_operator", "Furnace Operator", "Employee"),
    F("operator_name", "Data", "Operator Name", fetch_from="furnace_operator.employee_name", read_only=1),
    C(),
    L("metal_grade", "Metal Grade", "Foundry Metal Grade", reqd=1, bold=1, in_standard_filter=1),
    F("production_method", "Select", "Production Method", "Machine\nManual\nMixed", default="Machine"),
    F("heat_qc_status", "Select", "Heat QC", "Pending\nApproved\nRejected", default="Pending", read_only=1, no_copy=1),
    F("mech_test_status", "Select", "QTM Status", "Not Required\nPending\nPassed\nFailed", default="Pending", read_only=1, no_copy=1),
    S("Furnace Charge (actual batches – deducted from stock on Melting Completed)"),
    F("fetch_charge_batches", "Button", "Suggest Approved RM Batches"),
    F("charge", "Table", "Charge", "Foundry Heat Charge"),
    F("planned_charge_weight", "Float", "Planned Charge (kg)"),
    C(),
    RO("total_charge_weight", "Float", "Total Charge (kg)", bold=1),
    RO("charge_cost", "Currency", "Charge Material Cost"),
    S("Melting"),
    F("melting_start", "Datetime", "Melting Start"),
    F("melting_end", "Datetime", "Melting End"),
    F("actual_molten_weight", "Float", "Actual Molten Metal (kg)", bold=1),
    F("tap_temperature", "Float", "Metal Temperature (°C)"),
    F("holding_time_min", "Int", "Holding Time (min)"),
    C(),
    F("power_units_kwh", "Float", "Power Consumed (kWh)"),
    F("fuel_kg", "Float", "Coke / Fuel (kg)"),
    RO("melting_energy_cost", "Currency", "Power + Fuel + Furnace Cost"),
    RO("metal_recovery_pct", "Percent", "Metal Recovery %"),
    RO("melt_loss_kg", "Float", "Melting Loss (kg)"),
    RO("correction_weight", "Float", "Corrective Additions (kg)"),
    RO("melting_stock_entry", "Link", "Melting Stock Entry", "Stock Entry"),
    S("Heat QC & Test Bars"),
    RO("latest_heat_qc", "Link", "Latest Heat QC", "Foundry Heat QC"),
    RO("qc_attempts", "Int", "QC Attempts"),
    C(),
    RO("test_bars_created", "Int", "Test Bars Created"),
    S("Allocation to Work Orders (one heat → many compatible WOs)"),
    F("fetch_allocations", "Button", "Suggest Open Work Orders of this Grade"),
    F("allocations", "Table", "Allocations", "Foundry Heat Allocation"),
    S("Pouring"),
    RO("pouring_start", "Datetime", "Pouring Start"),
    RO("pouring_end", "Datetime", "Pouring End"),
    C(),
    RO("total_pouring_weight", "Float", "Total Poured (kg)", bold=1),
    RO("pouring_utilization_pct", "Percent", "Pouring Utilization %"),
    S("Heat Close & Metal Balance"),
    F("residual_metal_weight", "Float", "Residual Metal → Pigs/Returns (kg)"),
    F("recorded_metal_loss", "Float", "Recorded Loss: slag / spill (kg)"),
    F("other_accounted_weight", "Float", "Other Accounted (kg)"),
    C(),
    RO("unexplained_variance", "Float", "Unexplained Variance (kg)", bold=1),
    F("variance_reason", "Small Text", "Variance Reason (mandatory if beyond tolerance)"),
    RO("close_stock_entry", "Link", "Close Stock Entry", "Stock Entry"),
    C(),
    RO("heat_cost", "Currency", "Total Heat Cost"),
    RO("cost_per_kg", "Currency", "Cost per kg Molten"),
    F("remarks", "Small Text", "Remarks"),
], perms=[(ADM, "d"), (FS, "w"), (MO, "w"), (HQ, "r"), (PO, "r"), (PP, "r"), (OWN, "r"), (QTM, "r"), (FQM, "r"), (AM, "r"), (PS, "r")],
    autoname="HEAT-.YYYY.-.#####", search_fields="metal_grade,status,production_date",
    list_fields=["production_date", "metal_grade", "furnace", "status"])

DT("Foundry Heat QC", [
    L("heat", "Heat No.", "Foundry Heat Register", reqd=1, bold=1),
    L("metal_grade", "Metal Grade", "Foundry Metal Grade", fetch_from="heat.metal_grade", read_only=1),
    RO("attempt_no", "Int", "Attempt No."),
    C(),
    F("sample_id", "Data", "Sample ID"),
    F("sample_time", "Datetime", "Sample Time", default="Now"),
    L("spectrometer", "Spectrometer", "Foundry Test Equipment"),
    L("inspector", "Inspector", "User", default="__user"),
    S("Corrective Additions (only for re-test after rejection)", collapsible=1),
    F("corrective_additions", "Table", "Corrective Additions", "Foundry Heat Correction"),
    RO("correction_stock_entry", "Link", "Correction Stock Entry", "Stock Entry"),
    S("Chemical Composition (limits from Metal Grade)"),
    F("readings", "Table", "Readings", "Foundry QC Reading"),
    S("Temperature & Slag"),
    F("metal_temperature", "Float", "Metal Temperature (°C)", reqd=1),
    RO("temp_min", "Float", "Grade Min Temp", fetch_from="metal_grade.min_pour_temp"),
    RO("temp_max", "Float", "Grade Max Temp", fetch_from="metal_grade.max_pour_temp"),
    C(),
    F("slag_condition", "Select", "Slag Condition", "\nClean\nAcceptable\nExcess Slag", reqd=1),
    F("spectro_report", "Attach", "Spectrometer Report"),
    S("Decision"),
    RO("auto_result", "Select", "System Evaluation", "\nWithin Spec\nOut of Spec\nIncomplete", bold=1),
    F("qc_decision", "Select", "Inspector Decision", "\nApproved\nRejected", reqd=1, bold=1),
    C(),
    F("override_reason", "Small Text", "Override Reason (approving Out of Spec)"),
    F("remarks", "Small Text", "Remarks"),
], perms=[(ADM, "s"), (HQ, "s"), (FS, "w"), (MO, "r"), (OWN, "r"), (FQM, "s")],
    autoname="HQC-.YY.-.#####", submittable=True, title_field="heat",
    list_fields=["heat", "attempt_no", "auto_result", "qc_decision"])

DT("Foundry Mould Inspection", [
    L("heat", "Heat No.", "Foundry Heat Register", reqd=1),
    L("work_order", "Work Order", "Foundry Work Order", reqd=1),
    L("item_code", "Product", "Item", fetch_from="work_order.item_code", read_only=1),
    L("pattern", "Pattern", "Foundry Pattern Register", fetch_from="work_order.pattern", fetch_if_empty=1),
    C(),
    F("mould_ids", "Data", "Mould Identification"),
    F("moulds_inspected", "Int", "Moulds Inspected", reqd=1),
    F("sand_moisture_pct", "Float", "Sand Moisture %"),
    F("mould_hardness", "Float", "Mould Hardness / Strength"),
    F("approved_temp_range", "Data", "Approved Pouring Temp Range", read_only=1),
    S("Checklist"),
    F("checklist", "Table", "Checklist", "Foundry Checklist Item"),
    S("Decision"),
    F("result", "Select", "Result", "\nApproved\nRejected\nHold", reqd=1, bold=1),
    L("inspector", "Inspector", "User", default="__user"),
    C(),
    F("remarks", "Small Text", "Remarks"),
], perms=[(ADM, "s"), (HQ, "s"), (PS, "s"), (PO, "w"), (OWN, "r")],
    autoname="MQC-.YY.-.#####", submittable=True, title_field="work_order",
    list_fields=["heat", "work_order", "result"])

DT("Foundry Pouring Entry", [
    L("heat", "Heat No.", "Foundry Heat Register", reqd=1, bold=1),
    L("metal_grade", "Metal Grade", "Foundry Metal Grade", fetch_from="heat.metal_grade", read_only=1),
    L("company", "Company", "Company", fetch_from="heat.company", read_only=1),
    C(),
    F("posting_date", "Date", "Date", default="Today", reqd=1),
    F("pouring_start", "Datetime", "Pouring Start", default="Now"),
    F("pouring_end", "Datetime", "Pouring End"),
    L("pouring_operator", "Pouring Operator", "Employee"),
    C(),
    RO("available_metal", "Float", "Molten Metal Available (kg)"),
    RO("total_pour_weight", "Float", "Total Poured (kg)", bold=1),
    RO("total_moulds", "Int", "Total Moulds"),
    S("Pouring Details"),
    F("fetch_rows", "Button", "Fetch Allocated Work Orders"),
    F("items", "Table", "Pouring", "Foundry Pouring Detail"),
    S("Pouring QC"),
    F("result", "Select", "Pouring QC Result", "\nAccepted\nHold\nRejected", reqd=1),
    F("last_pour_of_heat", "Check", "This is the last pour of the heat"),
    C(),
    F("abnormalities", "Small Text", "Abnormalities"),
    RO("stock_entry", "Link", "Stock Entry", "Stock Entry"),
], perms=[(ADM, "s"), (PO, "w"), (PS, "s"), (HQ, "s"), (FS, "s"), (OWN, "r")],
    autoname="POUR-.YY.-.#####", submittable=True, title_field="heat",
    list_fields=["heat", "posting_date", "total_pour_weight", "result"])

DT("Foundry Casting Production Entry", [
    L("heat", "Heat No.", "Foundry Heat Register", reqd=1),
    L("pouring_entry", "Pouring Entry", "Foundry Pouring Entry", reqd=1),
    L("work_order", "Work Order", "Foundry Work Order", reqd=1),
    L("company", "Company", "Company", fetch_from="heat.company", read_only=1),
    C(),
    L("item_code", "Product", "Item", fetch_from="work_order.item_code", read_only=1),
    F("marking", "Data", "Marking", fetch_from="work_order.marking", read_only=1),
    L("pattern", "Pattern", "Foundry Pattern Register", fetch_from="work_order.pattern", fetch_if_empty=1),
    F("production_method", "Data", "Method", fetch_from="work_order.production_method", read_only=1),
    F("posting_date", "Date", "Date", default="Today", reqd=1),
    S("Cooling & Shakeout"),
    F("cooling_start", "Datetime", "Cooling Start"),
    F("cooling_end", "Datetime", "Cooling End / Shakeout"),
    F("moulds", "Int", "Moulds Knocked Out"),
    C(),
    F("metal_consumed_weight", "Float", "Poured Metal Consumed (kg)", reqd=1, description="Auto-filled from the pouring entry; this kg of molten metal is consumed."),
    F("casting_weight", "Float", "Casting Wt / Pc (kg)", fetch_from="work_order.casting_weight", fetch_if_empty=1),
    S("Output"),
    F("total_castings", "Float", "Total Castings Separated", reqd=1),
    F("good_qty", "Float", "Good Castings", reqd=1, bold=1),
    F("rejected_qty", "Float", "Rejected Castings"),
    C(),
    F("runner_riser_weight", "Float", "Runner & Riser Returned (kg)"),
    F("rejected_scrap_weight", "Float", "Rejected Casting Weight (kg)"),
    RO("weight_variance", "Float", "Weight Variance (kg)"),
    S("Moulding / Knockout Workers (piece rate)", collapsible=1),
    L("moulding_operation", "Moulding Operation", "Foundry Operation Master"),
    F("workers", "Table", "Workers", "Foundry Worker Output"),
    S("Result"),
    RO("batch_no", "Link", "Casting Batch Created", "Batch"),
    RO("stock_entry", "Link", "Stock Entry", "Stock Entry"),
    C(),
    RO("metal_cost", "Currency", "Metal Cost"),
    RO("scrap_value", "Currency", "Scrap Credit"),
    F("remarks", "Small Text", "Remarks"),
], perms=[(ADM, "s"), (PS, "s"), (PO, "w"), (OWN, "r"), (AM, "r")],
    autoname="CAST-.YY.-.#####", submittable=True, title_field="work_order",
    list_fields=["heat", "work_order", "good_qty", "rejected_qty"])

DT("Foundry Operation Entry", [
    L("work_order", "Work Order", "Foundry Work Order", reqd=1, bold=1),
    L("item_code", "Product", "Item", fetch_from="work_order.item_code", read_only=1),
    F("marking", "Data", "Marking", fetch_from="work_order.marking", read_only=1),
    L("batch_no", "Casting Batch", "Batch", reqd=1),
    F("heat", "Data", "Heat No.", fetch_from="batch_no.fdy_heat", read_only=1),
    L("company", "Company", "Company", fetch_from="work_order.company", read_only=1),
    C(),
    L("operation", "Operation", "Foundry Operation Master", reqd=1, bold=1),
    F("operation_type", "Data", "Operation Type", fetch_from="operation.operation_type", read_only=1),
    L("workstation", "Workstation / Machine", "Workstation"),
    F("is_rework", "Check", "Rework Pass"),
    F("posting_date", "Date", "Date", default="Today", reqd=1),
    F("shift", "Select", "Shift", SHIFT),
    C(),
    F("start_time", "Datetime", "Start"),
    F("end_time", "Datetime", "End"),
    RO("available_qty", "Float", "Available for this Operation"),
    S("Quantities"),
    F("input_qty", "Float", "Input Qty", reqd=1, bold=1),
    F("accepted_qty", "Float", "Completed OK"),
    C(),
    F("rejected_qty", "Float", "Rejected"),
    L("reject_defect", "Rejection Defect", "Foundry Defect Master", depends_on="rejected_qty"),
    C(),
    F("rework_qty", "Float", "Sent for Rework"),
    RO("pending_qty", "Float", "Pending"),
    S("Workers (piece rate)"),
    F("workers", "Table", "Workers", "Foundry Worker Output"),
    S("Heat Treatment", depends_on="eval:doc.operation_type=='Heat Treatment'"),
    F("ht_batch_no", "Data", "HT Batch No."),
    L("ht_furnace", "HT Furnace", "Foundry Furnace Register"),
    F("ht_type", "Data", "Treatment Type"),
    C(),
    F("ht_temperature", "Float", "Actual Temperature (°C)"),
    F("ht_hold_minutes", "Int", "Actual Holding (min)"),
    F("ht_cooling_method", "Data", "Cooling Method"),
    F("ht_cycle_chart", "Attach", "Cycle Chart"),
    S("Painting", depends_on="eval:doc.operation_type=='Painting'"),
    F("paint_type", "Data", "Paint Type"),
    F("paint_colour", "Data", "Colour"),
    F("surface_preparation", "Data", "Surface Preparation"),
    C(),
    F("coating_microns", "Float", "Measured Coating (µm)"),
    F("drying_time_min", "Int", "Drying Time (min)"),
    S("Consumables Used (paint, grinding wheels, shot…)", collapsible=1),
    F("consumables", "Table", "Consumables", "Foundry Consumable"),
    S("Result"),
    F("inspection_result", "Select", "Operator Check", "\nOK\nNot OK"),
    F("remarks", "Small Text", "Remarks"),
    C(),
    RO("reject_stock_entry", "Link", "Rejection Stock Entry", "Stock Entry"),
    RO("consumable_stock_entry", "Link", "Consumable Stock Entry", "Stock Entry"),
    RO("consumable_cost", "Currency", "Consumable Cost"),
], perms=[(ADM, "s"), (PS, "s"), (GS, "s"), (LS, "w"), (OWN, "r"), (VQ, "r"), (AM, "r")],
    autoname="OPE-.YY.-.#####", submittable=True, title_field="operation",
    search_fields="work_order,batch_no,operation",
    list_fields=["work_order", "operation", "input_qty", "accepted_qty", "rejected_qty"])

DT("Foundry Visual Inspection", [
    L("work_order", "Work Order", "Foundry Work Order", reqd=1),
    L("item_code", "Product", "Item", fetch_from="work_order.item_code", read_only=1),
    F("marking", "Data", "Marking", fetch_from="work_order.marking", read_only=1),
    L("batch_no", "Casting Batch", "Batch", reqd=1),
    F("heat", "Data", "Heat No.", fetch_from="batch_no.fdy_heat", read_only=1),
    L("company", "Company", "Company", fetch_from="work_order.company", read_only=1),
    C(),
    F("stage", "Select", "Stage", "After Shakeout\nAfter Operation\nFinal", reqd=1, bold=1),
    L("operation", "After Operation", "Foundry Operation Master", depends_on="eval:doc.stage=='After Operation'"),
    F("inspection_datetime", "Datetime", "Inspected On", default="Now"),
    L("inspector", "Inspector", "User", default="__user"),
    RO("available_qty", "Float", "Awaiting Inspection"),
    S("Quantities"),
    F("inspected_qty", "Float", "Inspected Qty", reqd=1, bold=1),
    F("passed_qty", "Float", "Pass"),
    C(),
    F("rework_qty", "Float", "Rework"),
    F("hold_qty", "Float", "Hold"),
    F("rejected_qty", "Float", "Fail / Reject"),
    RO("result", "Select", "Result", "\nPass\nPartial\nFail\nHold"),
    S("Checks"),
    F("chk_cracks", "Check", "Surface Cracks"),
    F("chk_blowholes", "Check", "Blow Holes"),
    F("chk_porosity", "Check", "Porosity"),
    F("chk_sand_inclusion", "Check", "Sand Inclusion"),
    F("chk_shrinkage", "Check", "Shrinkage"),
    C(),
    F("chk_cold_shut", "Check", "Cold Shut"),
    F("chk_misrun", "Check", "Misrun"),
    F("chk_shape", "Check", "Shape / Dimensional Appearance"),
    F("chk_grinding", "Check", "Grinding Quality"),
    F("chk_paint", "Check", "Paint Finish"),
    F("chk_note", "HTML", "Note", options="<small class='text-muted'>Tick a box = defect observed. Record quantities per defect below.</small>"),
    S("Defects"),
    F("defects", "Table", "Defects", "Foundry Defect Detail"),
    F("photo", "Attach Image", "Inspection Photo"),
    F("remarks", "Small Text", "Inspector Remarks"),
    RO("reject_stock_entry", "Link", "Rejection Stock Entry", "Stock Entry"),
    RO("ncr", "Link", "NCR", "Foundry Non Conformance Report"),
], perms=[(ADM, "s"), (VQ, "s"), (FQM, "s"), (PS, "r"), (OWN, "r")],
    autoname="VQC-.YY.-.#####", submittable=True, title_field="work_order",
    list_fields=["work_order", "stage", "inspected_qty", "passed_qty", "result"])

DT("Foundry Test Bar Register", [
    L("heat", "Heat No.", "Foundry Heat Register", reqd=1, bold=1),
    L("metal_grade", "Metal Grade", "Foundry Metal Grade", fetch_from="heat.metal_grade", read_only=1),
    F("identification", "Data", "Test Bar Marking"),
    F("sample_type", "Select", "Sample Type", "Separately Cast\nAttached\nKeel Block\nY-Block\nOther", default="Separately Cast"),
    F("quantity", "Int", "Bars", default="1"),
    C(),
    F("collection_datetime", "Datetime", "Collected On"),
    L("collected_by", "Collected By", "Employee"),
    F("preparation_status", "Select", "Preparation", "Pending\nMachined\nReady for Test", default="Pending"),
    F("location", "Data", "Sample Location"),
    F("test_status", "Select", "Test Status", "Pending\nPassed\nFailed\nRetest", default="Pending", read_only=1, no_copy=1, bold=1),
    RO("latest_test", "Link", "Latest Test", "Foundry QTM Test Result"),
], perms=[(ADM, "d"), (QTM, "w"), (HQ, "w"), (MO, "w"), (FQM, "w"), (OWN, "r")],
    title_field="heat", list_fields=["heat", "metal_grade", "preparation_status", "test_status"])

DT("Foundry QTM Test Result", [
    L("test_bar", "Test Bar", "Foundry Test Bar Register", reqd=1),
    L("heat", "Heat No.", "Foundry Heat Register", fetch_from="test_bar.heat", read_only=1),
    L("metal_grade", "Metal Grade", "Foundry Metal Grade", fetch_from="test_bar.metal_grade", read_only=1),
    L("retest_of", "Retest Of", "Foundry QTM Test Result"),
    C(),
    L("test_machine", "Test Machine (UTM)", "Foundry Test Equipment", reqd=1),
    F("calibration_due", "Date", "Calibration Due", fetch_from="test_machine.calibration_due_date", read_only=1),
    F("test_date", "Date", "Test Date", default="Today", reqd=1),
    L("operator", "Operator", "User", default="__user"),
    F("test_standard", "Data", "Test Standard"),
    S("Results (requirements from Metal Grade)"),
    F("readings", "Table", "Readings", "Foundry QC Reading"),
    S("Result"),
    RO("result", "Select", "Result", "\nPass\nFail", bold=1),
    F("report", "Attach", "Test Report"),
    C(),
    F("remarks", "Small Text", "Remarks"),
    RO("ncr", "Link", "NCR", "Foundry Non Conformance Report"),
], perms=[(ADM, "s"), (QTM, "s"), (FQM, "s"), (HQ, "r"), (OWN, "r")],
    autoname="QTM-.YY.-.#####", submittable=True, title_field="heat",
    list_fields=["test_bar", "heat", "result"])

DT("Foundry Load Test", [
    L("work_order", "Work Order", "Foundry Work Order", reqd=1),
    L("customer", "Customer", "Customer", fetch_from="work_order.customer", read_only=1),
    L("sales_order", "Sales Order", "Sales Order", fetch_from="work_order.sales_order", read_only=1),
    L("item_code", "Product", "Item", fetch_from="work_order.item_code", read_only=1),
    F("marking", "Data", "Marking", fetch_from="work_order.marking", read_only=1),
    C(),
    L("batch_no", "Lot / Batch", "Batch", reqd=1),
    F("heat", "Data", "Heat No.", fetch_from="batch_no.fdy_heat", read_only=1),
    F("sample_id", "Data", "Sample Identification", reqd=1),
    L("retest_of", "Retest Of", "Foundry Load Test"),
    S("Machine"),
    L("test_machine", "Test Machine", "Foundry Test Equipment", reqd=1),
    F("calibration_due", "Date", "Calibration Due", fetch_from="test_machine.calibration_due_date", read_only=1),
    C(),
    F("test_date", "Date", "Test Date", default="Today", reqd=1),
    L("operator", "Operator", "Employee"),
    S("Test"),
    F("required_load_kn", "Float", "Required Load (kN)", read_only=1),
    F("required_hold_seconds", "Int", "Required Hold (sec)", read_only=1),
    F("max_deflection_mm", "Float", "Max Allowed Set (mm)", read_only=1),
    C(),
    F("actual_load_kn", "Float", "Actual Applied Load (kN)", reqd=1),
    F("holding_seconds", "Int", "Actual Hold (sec)", reqd=1),
    F("deflection_mm", "Float", "Measured Set / Deflection (mm)"),
    F("cracked", "Check", "Crack / Failure Observed"),
    S("Result"),
    RO("result", "Select", "Result", "\nPass\nFail", bold=1),
    F("report", "Attach", "Test Report"),
    L("inspector", "Approved By", "User", default="__user"),
    C(),
    F("remarks", "Small Text", "Remarks"),
    RO("ncr", "Link", "NCR", "Foundry Non Conformance Report"),
], perms=[(ADM, "s"), (LTI, "s"), (FQM, "s"), (OWN, "r"), (PS, "r")],
    autoname="LT-.YY.-.#####", submittable=True, title_field="work_order",
    list_fields=["work_order", "batch_no", "actual_load_kn", "result"])

DT("Foundry Final QC", [
    L("work_order", "Work Order", "Foundry Work Order", reqd=1, bold=1),
    L("item_code", "Product", "Item", fetch_from="work_order.item_code", read_only=1),
    F("marking", "Data", "Marking", fetch_from="work_order.marking", read_only=1),
    L("customer", "Customer", "Customer", fetch_from="work_order.customer", read_only=1),
    L("sales_order", "Sales Order", "Sales Order", fetch_from="work_order.sales_order", read_only=1),
    L("company", "Company", "Company", fetch_from="work_order.company", read_only=1),
    C(),
    L("batch_no", "Casting Batch", "Batch", reqd=1),
    F("heat", "Data", "Heat No.", fetch_from="batch_no.fdy_heat", read_only=1),
    F("posting_date", "Date", "Date", default="Today", reqd=1),
    L("inspector", "Inspector", "User", default="__user"),
    RO("available_qty", "Float", "Ready for Final QC"),
    S("Mandatory Checklist (auto-built from product & customer spec)"),
    F("refresh_checklist", "Button", "Refresh Checklist"),
    F("checklist", "Table", "Checklist", "Foundry Final QC Check"),
    S("Manual Verification"),
    F("dimensional_result", "Select", "Dimensional Inspection", "\nOK\nNot OK\nN/A"),
    F("marking_verified", "Check", "Customer Marking A/B/C Verified"),
    F("quantity_verified", "Check", "Quantity Physically Verified"),
    C(),
    F("packing_ready", "Check", "Ready for Packing"),
    F("dimension_report", "Attach", "Dimension Report"),
    S("Decision"),
    F("qty_offered", "Float", "Qty Offered", reqd=1),
    F("approved_qty", "Float", "Approved → Finished Goods", bold=1),
    F("rejected_qty", "Float", "Rejected"),
    C(),
    RO("decision", "Select", "Decision", "\nApproved\nPartially Approved\nRejected"),
    F("remarks", "Small Text", "Remarks"),
    RO("stock_entry", "Link", "Release Stock Entry", "Stock Entry"),
], perms=[(ADM, "s"), (FQM, "s"), (VQ, "w"), (OWN, "r"), (PK, "r"), (DM, "r")],
    autoname="FQC-.YY.-.#####", submittable=True, title_field="work_order",
    list_fields=["work_order", "batch_no", "approved_qty", "decision"])

DT("Foundry Labour Production Entry", [
    F("worker_type", "Select", "Worker Type", "Employee\nContractor", default="Employee", reqd=1),
    L("employee", "Employee", "Employee", depends_on="eval:doc.worker_type=='Employee'"),
    L("contractor", "Contractor", "Supplier", depends_on="eval:doc.worker_type=='Contractor'"),
    F("worker_name", "Data", "Worker Name", bold=1),
    C(),
    F("posting_date", "Date", "Date", default="Today", reqd=1),
    F("shift", "Select", "Shift", SHIFT),
    L("company", "Company", "Company"),
    S("Work"),
    L("work_order", "Work Order", "Foundry Work Order"),
    L("operation", "Operation", "Foundry Operation Master", reqd=1),
    L("item_code", "Product", "Item"),
    F("marking", "Data", "Marking"),
    F("heat", "Data", "Heat No."),
    C(),
    L("operation_entry", "Operation Entry", "Foundry Operation Entry", read_only=1),
    L("casting_entry", "Casting Entry", "Foundry Casting Production Entry", read_only=1),
    F("source_row", "Data", "Source Row", hidden=1, read_only=1, no_copy=1),
    S("Quantity & Amount"),
    F("completed_qty", "Float", "Completed Pcs", reqd=1),
    F("accepted_qty", "Float", "Accepted Pcs"),
    F("rejected_qty", "Float", "Rejected Pcs"),
    C(),
    RO("payment_basis", "Data", "Payment Basis"),
    RO("payable_qty", "Float", "Payable Pcs"),
    F("rate_per_pc", "Currency", "Rate per Pc"),
    RO("labour_amount", "Currency", "Labour Amount", bold=1),
    C(),
    RO("payment_status", "Select", "Payment Status", "Unpaid\nPaid", default="Unpaid"),
    RO("labour_payment", "Link", "Labour Payment", "Foundry Labour Payment"),
], perms=[(ADM, "s"), (LS, "s"), (GS, "w"), (PS, "w"), (AM, "r"), (OWN, "r")],
    autoname="LAB-.YY.-.#####", submittable=True, title_field="worker_name",
    search_fields="worker_name,operation,work_order",
    list_fields=["worker_name", "operation", "posting_date", "payable_qty", "labour_amount", "payment_status"])

DT("Foundry Labour Payment", [
    L("company", "Company", "Company", reqd=1),
    F("worker_type", "Select", "Pay", "Employee\nContractor", reqd=1, default="Employee"),
    F("from_date", "Date", "From", reqd=1),
    F("to_date", "Date", "To", reqd=1),
    C(),
    F("posting_date", "Date", "Payroll / Posting Date", default="Today", reqd=1),
    L("contractor", "Only this Contractor", "Supplier", depends_on="eval:doc.worker_type=='Contractor'"),
    F("get_entries", "Button", "Get Approved Unpaid Entries"),
    S("Entries"),
    F("entries", "Table", "Entries", "Foundry Labour Payment Item"),
    RO("total_amount", "Currency", "Total", bold=1),
    RO("created_documents", "Small Text", "Created Documents"),
], perms=[(ADM, "s"), (AM, "s"), (LS, "w"), (OWN, "r")],
    autoname="LPAY-.YY.-.#####", submittable=True, list_fields=["worker_type", "from_date", "to_date", "total_amount"])

DT("Foundry Sand Recovery Entry", [
    F("posting_date", "Date", "Date", default="Today", reqd=1),
    L("company", "Company", "Company", reqd=1),
    L("heat", "Heat No.", "Foundry Heat Register"),
    L("work_order", "Production Batch / WO", "Foundry Work Order"),
    L("responsible_employee", "Responsible", "Employee"),
    C(),
    F("used_sand_weight", "Float", "Used Sand Processed (kg)", reqd=1),
    F("magnetic_separation_done", "Check", "Magnetic Separation Done"),
    F("moisture_pct", "Float", "Moisture %"),
    F("sand_test_result", "Select", "Sand Quality Test", "Pending\nApproved\nRejected", default="Pending", reqd=1),
    S("Output"),
    F("recovered_sand_weight", "Float", "Recovered Sand (kg)"),
    F("rejected_sand_weight", "Float", "Rejected Sand (kg)"),
    RO("reusable_sand_weight", "Float", "Reusable Sand (kg)"),
    C(),
    F("iron_particles_weight", "Float", "Iron Particles (kg)"),
    F("metal_scrap_weight", "Float", "Metal Scrap Pieces (kg)"),
    F("dust_waste_weight", "Float", "Dust / Other Waste (kg)"),
    C(),
    RO("recovery_yield_pct", "Percent", "Sand Recovery Yield %"),
    RO("unaccounted_weight", "Float", "Unaccounted (kg)"),
    RO("stock_entry", "Link", "Stock Entry", "Stock Entry"),
], perms=[(ADM, "s"), (PS, "s"), (STM, "w"), (OWN, "r")],
    autoname="SAND-.YY.-.#####", submittable=True, list_fields=["posting_date", "used_sand_weight", "reusable_sand_weight", "sand_test_result"])

DT("Foundry Scrap Recovery Entry", [
    F("posting_date", "Date", "Date", default="Today", reqd=1),
    L("company", "Company", "Company", reqd=1),
    F("action", "Select", "Action", "Record New Scrap\nApprove Scrap for Reuse\nReject Scrap for Reuse", reqd=1, bold=1),
    C(),
    F("scrap_category", "Select", "Scrap Category",
      "Internal Reusable Casting Scrap\nRejected Casting Scrap\nRunner and Riser Scrap\nFurnace Scrap\nIron Particles\nExternal Scrap", reqd=1),
    L("item_code", "Scrap Item", "Item", reqd=1),
    L("batch_no", "Scrap Batch (for approval)", "Batch", depends_on="eval:doc.action!='Record New Scrap'"),
    S("Source"),
    L("heat", "Source Heat", "Foundry Heat Register"),
    L("work_order", "Source Work Order", "Foundry Work Order"),
    L("metal_grade", "Metal Grade", "Foundry Metal Grade", reqd=1),
    C(),
    F("weight_kg", "Float", "Weight (kg)", reqd=1),
    F("remarks", "Small Text", "Remarks"),
    RO("new_batch", "Link", "Batch Created", "Batch"),
    RO("stock_entry", "Link", "Stock Entry", "Stock Entry"),
], perms=[(ADM, "s"), (FS, "s"), (STM, "s"), (PS, "w"), (OWN, "r")],
    autoname="SCRP-.YY.-.#####", submittable=True, list_fields=["action", "scrap_category", "metal_grade", "weight_kg"])

DT("Foundry Packing Entry", [
    L("company", "Company", "Company", reqd=1),
    L("sales_order", "Sales Order", "Sales Order", reqd=1),
    L("customer", "Customer", "Customer", fetch_from="sales_order.customer", read_only=1),
    C(),
    F("posting_date", "Date", "Packing Date", default="Today", reqd=1),
    L("responsible_person", "Responsible Person", "Employee"),
    F("packing_material", "Data", "Packing Material (pallet / crate / strapping)"),
    F("status", "Select", "Status", "Draft\nPacked\nDelivered", default="Draft", read_only=1, no_copy=1),
    S("Packages"),
    F("get_items", "Button", "Get QC-Approved Stock"),
    F("items", "Table", "Packages", "Foundry Packing Item"),
    RO("total_qty", "Float", "Total Qty"),
    C(),
    RO("total_weight", "Float", "Total Weight (kg)"),
    RO("delivery_note", "Link", "Delivery Note", "Delivery Note"),
], perms=[(ADM, "s"), (PK, "s"), (DM, "s"), (OWN, "r"), (SM, "r")],
    autoname="PACK-.YY.-.#####", submittable=True, title_field="customer",
    list_fields=["customer", "sales_order", "total_qty", "status"])

DT("Foundry Non Conformance Report", [
    F("ncr_type", "Select", "NCR Type", "Raw Material\nHeat Chemistry\nMechanical Test\nLoad Test\nVisual\nFinal QC\nCustomer Complaint\nOther", reqd=1),
    L("source_doctype", "Source Type", "DocType", read_only=1),
    F("source_name", "Dynamic Link", "Source Document", "source_doctype", read_only=1),
    F("posting_date", "Date", "Date", default="Today"),
    F("status", "Select", "Status", "Open\nDisposition Approved\nClosed", default="Open", read_only=1, no_copy=1),
    C(),
    L("heat", "Heat No.", "Foundry Heat Register"),
    L("work_order", "Work Order", "Foundry Work Order"),
    L("batch_no", "Batch", "Batch"),
    L("item_code", "Item", "Item"),
    F("qty", "Float", "Affected Qty"),
    S("Problem"),
    F("description", "Small Text", "Non-Conformance", reqd=1),
    F("root_cause", "Small Text", "Root Cause"),
    F("corrective_action", "Small Text", "Corrective / Preventive Action"),
    S("Disposition (on submit)"),
    F("disposition", "Select", "Disposition", "\nRework\nScrap\nUse As Is (Concession)\nReturn to Supplier\nRetest", reqd=1),
    F("disposition_remarks", "Small Text", "Disposition Remarks"),
    C(),
    RO("approved_by", "Link", "Approved By", "User"),
    RO("stock_entry", "Link", "Stock Entry", "Stock Entry"),
], perms=[(ADM, "s"), (FQM, "s"), (VQ, "w"), (HQ, "w"), (QTM, "w"), (LTI, "w"), (RMQ, "w"), (PS, "w"), (OWN, "r")],
    autoname="NCR-.YY.-.#####", submittable=True, title_field="ncr_type",
    list_fields=["ncr_type", "heat", "work_order", "qty", "status"])

DT("Foundry Override Log", [
    L("reference_doctype", "Document Type", "DocType", read_only=1),
    F("reference_name", "Dynamic Link", "Document", "reference_doctype", read_only=1),
    F("rule", "Data", "Rule Overridden", read_only=1),
    C(),
    L("user", "User", "User", read_only=1),
    F("timestamp", "Datetime", "Timestamp", read_only=1),
    S(),
    F("reason", "Small Text", "Reason", read_only=1),
], perms=[(ADM, "r"), (OWN, "r"), (FQM, "r")],
    autoname="OVR-.YY.-.#####", list_fields=["reference_doctype", "reference_name", "rule", "user"])


# =====================================================================
def scrub(name):
    return name.lower().replace(" ", "_").replace("-", "_")


def classname(name):
    return name.replace(" ", "").replace("-", "")


def main():
    for d in DOCTYPES:
        folder = os.path.join(DT_DIR, scrub(d["name"]))
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, scrub(d["name"]) + ".json"), "w") as f:
            json.dump(d, f, indent=1, sort_keys=True, ensure_ascii=False)
            f.write("\n")
        init = os.path.join(folder, "__init__.py")
        if not os.path.exists(init):
            open(init, "w").close()
        py = os.path.join(folder, scrub(d["name"]) + ".py")
        if not os.path.exists(py):
            with open(py, "w") as f:
                f.write("# Copyright (c) 2026, EDCons Castings and contributors\n# For license information, please see license.txt\n\n")
                f.write("from frappe.model.document import Document\n\n\n")
                f.write(f"class {classname(d['name'])}(Document):\n\tpass\n")
    print(f"generated {len(DOCTYPES)} doctypes")


if __name__ == "__main__":
    main()

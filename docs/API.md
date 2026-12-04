# API reference

All endpoints are Frappe whitelisted methods: `GET/POST /api/method/<path>`. They need a logged-in session or an API key/secret, and standard DocType permissions apply. POST calls need the `X-Frappe-CSRF-Token` header when used from a browser session.

## Shop floor – `edcon_foundry.api.portal`
| Method | Args | Returns |
|---|---|---|
| `scan` | `code` – QR text, URL `…?code=DocType::name`, or a bare heat / lot / WO / pattern / test bar / package no. | status card: `title, status, facts[], rows[], actions[], operations[], batch, can_record` |
| `record_operation` (POST) | `batch, operation, input_qty, accepted_qty, rejected_qty, rework_qty, employee, reject_defect, submit=0` | `{name, docstatus}` – Foundry Operation Entry |
| `record_visual` (POST) | `batch, stage, inspected_qty, passed_qty, rework_qty, rejected_qty, operation, defect` | `{name}` – draft Visual Inspection |
| `home_counts` | – | pending counts per tile |
| `defects`, `my_employee` | – | lookup helpers |

## Dashboard – `edcon_foundry.api.dashboard`
| `get_dashboard` | `from_date, to_date` | KPIs, melt trend, defects, method split, heats, QC pending; money KPIs and customer/marking margins only for Owner / Accounts / Admin |

## Heats – `edcon_foundry.foundry_management.doctype.foundry_heat_register.foundry_heat_register`
| `get_approved_batches` | `metal_grade` | approved RM + compatible approved scrap in the RM store |
| `get_open_work_orders` | `metal_grade` | released WOs still needing metal (`metal_required`, `moulds_required`) |
| `suggest_charge` | `heat` | copies last heat's % mix scaled to planned charge, FIFO batches |
| Doc methods (`frm.call`) | `start_melting`, `complete_melting`, `close_heat(residual_metal_weight, recorded_metal_loss, other_accounted_weight, variance_reason)` | |

## Work orders – `…foundry_work_order.foundry_work_order`
| `get_availability` | `work_order, operation?, stage?` | pieces available for an operation / awaiting inspection / ready for Final QC |
| `get_batches` | `work_order` | lots with WIP and FG quantity |
| `update_wo_progress(name)` (python) | | recomputes progress & costing from source docs |

## Planning – `…foundry_production_plan.foundry_production_plan`
| `make_work_orders_from_sales_order` | `sales_order` | list of draft Foundry Work Orders |

## Traceability – `edcon_foundry.utils.trace`
| `affected_by_heat` | `heat` | lots, work orders, sales orders, customers and deliveries of a heat |

## Labour – `edcon_foundry.labour`
| `get_rate_api` | `operation, item_code, marking, employee, contractor, on_date` | applicable piece rate |

## Integration hints
* Spectrometer / UTM export: POST a `Foundry Heat QC` / `Foundry QTM Test Result` via `/api/resource/<doctype>` with `readings: [{parameter, reading}]`. Leave the decision to the inspector; the system never auto-approves.
* Weighbridge: write `actual_molten_weight` on the heat via `/api/resource/Foundry Heat Register/<name>` before *Complete Melting*.

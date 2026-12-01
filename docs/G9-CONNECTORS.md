# G9 connectors (piece 1): contract and local adapters

Date: 2026-12-01. Plan: docs/G9-PLAN.md. Package: `packages/brain-core/brain_core/connectors/`. New files only; no existing module, solver, default, weight or tolerance changed (default solve path untouched by construction: nothing in rolling/ imports the package).

## Contract
- `Source.pull() -> IngestReport`: canonical Factory + findings + data-quality score from the existing tolerant loader. Bad rows become findings, never silent coercion; unreadable or non-object input gives `factory=None` with a fatal finding, never an exception.
- `Sink.push(lines) -> PushReceipt`, reached only through `push_plan(factory, plan, cap_min, sink)`, which REFUSES (raises `PushRefused`, nothing sent) when the plan carries solver problems or the independent validator (`validate_window_plan`) finds any.
- `PlanLine(item, resource, start_date, quantity, sequence)`: ERP-shaped, system-neutral, deterministic order.

## Adapters
| Adapter | Reads/writes | needs_account | Tested |
|---|---|---|---|
| `CsvDirSource` / `CsvDirSink` | CSV directory (existing schema) / plan-lines CSV | no | round trip equals the canonical Factory, score 100; sink writes the validated lines |
| `JsonTablesSource` | `{table: [row objects]}` with the CSV schema's table/column names | no | round trip; bad rows give findings; unreadable/non-object input fatal finding |
| `RestSource` / `RestSink` | GET `{base}/tables/{table}`, POST `{base}/plan-lines`; injectable transport; optional Bearer token passed by the caller | yes (a real endpoint would) | ONLY against a local stdlib mock server on 127.0.0.1: round trip, token header sent only when given, HTTP 500 on a table gives a finding, connection refused gives findings, sink errors give `PushRefused` |

## What is NOT claimed
- No Odoo, SAP, MES or any real system was contacted. The JSON/REST layouts are generic; they are NOT verified Odoo/SAP field mappings (needs account: not tested live).
- No credential is stored or read by the package. The default transport is stdlib urllib, http/https only, 10 s timeout; a `file://` URL is rejected (tested).
- Data in tests is the synthetic F&B plant.

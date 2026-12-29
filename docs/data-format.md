# Data format

Each entry is one procedure in one country. The
[JSON Schema](../schema/procedure.schema.json) defines every field. This page explains
the choices behind it.

## Main sections

| Section | What it holds |
| --- | --- |
| `scope` | Who the entry is for and what it leaves out |
| `eligibility` | Conditions to meet |
| `documents` | What to have ready. `conditional` items must state their `condition` |
| `steps` | Steps in order, with the authority, the channels and the form |
| `fees` | `free`, `fixed`, `range` or `not_stated` |
| `deadlines` | Each rule in plain words |
| `good_to_know` | Other useful facts |
| `open_questions` | Gaps, contradictions and pages that could not be read |
| `sources` | The official pages, with the date they were read |
| `verification` | The status and the people who checked the entry |

## Sources

Facts cite sources by `id`. Validation fails if a fact has no source, cites an unknown
source, or if a listed source is never cited. `scope` and `summary` have no citations of
their own, so they must not contain facts that appear nowhere else.

- `accessed` is the date of the copy of the page that was read.
- `page_updated` is the date printed on the page, if there is one.
- `monitor: false` leaves a page out of the weekly check.

## Status

| Status | Meaning |
| --- | --- |
| `draft` | No person has checked every fact yet |
| `verified` | A person checked every fact, and there are no open questions |
| `outdated` | The entry is known to be wrong or no longer in force |

If a source is read again after the last check, the entry must be checked again. A
verified entry gets a warning after 180 days.

## Relation to CPSV-AP

The European Union's Core Public Service Vocabulary (CPSV-AP) describes public services
as linked data. OpenProcedures uses a simpler format that is easier to edit by hand. An
export to CPSV-AP is a possible next step and does not exist yet.

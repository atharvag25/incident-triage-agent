# Incident Lifecycle and Deduplication Design

## 1. Incident Lifecycle

An incident follows these states:

`New → Acknowledged → Investigating → Resolved → Closed`

| State | Description |
|---|---|
| New | Alert validated and incident created. |
| Acknowledged | Operator accepts responsibility. |
| Investigating | Diagnostics and root-cause analysis underway. |
| Resolved | Remediation completed; awaiting verification. |
| Closed | Recovery verified and incident completed. |

### Lifecycle Rules

- Every state transition must be validated.
- Record transition timestamps and the responsible actor.
- Resolved incidents require verification before closure.
- Recurring alerts may reopen a resolved incident according to a configurable recurrence policy.
- Closed incidents remain part of the audit history.

## 2. Alert Deduplication

Use `alert_id` as the unique identifier for an individual alert event.

Repeated processing of the same `alert_id` must not create duplicate records or side effects.

## 3. Incident Correlation

Use a composite fingerprint to identify alerts that may belong to the same incident.

Fingerprint fields:

- `alert_source`
- `service_name`
- `environment`
- `alert_type`
- `resource_id`, when available

Proposed fingerprint:

`SHA256(alert_source | service_name | environment | alert_type | resource_id)`

If `resource_id` is missing, use a documented fallback strategy and avoid grouping unrelated resources.

## 4. Correlation Rules

- Match incoming alerts against existing incidents using the fingerprint.
- Group matching alerts within a configurable correlation window.
- New matching alerts update the existing incident.
- Alerts with different fingerprints are not automatically merged.
- Recurrence after resolution follows an explicit reopening policy.
- Concurrent processing must not create duplicate incidents.

## 5. Reliability and Audit Requirements

- Deduplication must be idempotent.
- Concurrent duplicate events must be handled safely.
- Original alert payloads must remain traceable.
- Duplicate events must be recorded.
- Incident state transitions must be auditable.
- Correlation and recurrence windows must be configurable.

## 6. Implementation Scope

Week 2: Document the design and validate the local alert pipeline.

Later weeks: Implement persistent deduplication, concurrency protection, incident reopening and audit history.

No Azure resources are required for this design phase.
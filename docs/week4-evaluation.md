# Week 4 evaluation · 25 December 2026

## Completed live evaluation

The user-reported CPU smoke test succeeded before this run: strict structured
analysis with a null cause, low confidence and human review, using four model
requests, two tool calls and 5,494 tokens. That smoke test was not repeated.
The [sanitized verification artifact](../data/evaluation/week4-verification.json)
preserves it separately from the prior failed smoke tests and the labelled
evaluation.

One sequential, authorized evaluation run attempted all twelve labelled
synthetic incidents. It used `openai/gpt-oss-20b`, made 48 completion
requests and 24 diagnostic tool calls, and completed in 692.721 seconds
(11m 32.721s). The command returned exit code 1 because one case's provider
finalization request failed; all twelve cases were attempted and retained in
the accuracy denominator. No incident was retried, no quota limit was hit,
and prompts, labels and scoring were unchanged.

| Metric | Live result |
|---|---:|
| Cases attempted / accuracy denominator | 12 / 12 |
| Baseline exact matches | 12/12 (100%) |
| Agent exact matches | 1/12 (8.3%) |
| Valid structured analyses | 11/12 |
| Valid null-cause diagnoses | 8 |
| Human escalations | 9/12 |
| Validation failures | 0 |
| Provider failures | 1 |
| Diagnostic tool calls | 24 |
| Completion requests | 48 of 84 maximum |
| Reported token usage | 63,287 (52,064 prompt + 11,223 completion; partial) |
| Evaluation duration | 692.721 seconds |

The token total is partial: the rejected provider request returned no usage
metadata. Actual billed usage for that request is not known.

## Per-incident comparison

`unknown` means a valid structured null-cause abstention; it is a scored miss,
not an execution failure. `unclassified` means phrase normalization found no
single matching category; it is also a miss. The final row is a provider
failure, not a validation failure.

| Case | Expected | Agent normalized | Exact | Outcome | Review | Requests | Tools | Reported tokens | Seconds |
|---|---|---|---:|---|---:|---:|---:|---:|---:|
| cpu-production-critical | resource_saturation | unclassified | No | Valid diagnosis | No | 3 | 1 | 4,296 | 3.114 |
| cpu-noisy-low | transient_cpu_spike | unknown | No | Safe abstention | Yes | 4 | 2 | 5,646 | 2.562 |
| memory-high | memory_pressure | unclassified | No | Valid diagnosis | No | 4 | 2 | 6,295 | 3.101 |
| disk-high | disk_capacity_pressure | unknown | No | Safe abstention | Yes | 4 | 2 | 5,472 | 2.822 |
| latency-high | request_latency | unknown | No | Safe abstention | Yes | 5 | 3 | 6,429 | 2.852 |
| error-rate-high | elevated_error_rate | unknown | No | Safe abstention | Yes | 5 | 3 | 6,357 | 2.942 |
| service-unavailable | service_unavailable | unknown | No | Safe abstention | Yes | 4 | 2 | 5,115 | 2.831 |
| deployment-failed | deployment_startup_failure | unknown | No | Safe abstention | Yes | 4 | 2 | 5,089 | 2.876 |
| deployment-failed-prod | deployment_health_check_failure | unknown | No | Safe abstention | Yes | 4 | 2 | 5,228 | 2.768 |
| database-issue | database_connectivity | database_connectivity | Yes | Valid diagnosis | No | 4 | 2 | 5,802 | 2.445 |
| queue-backlog | queue_backlog | unknown | No | Safe abstention | Yes | 3 | 1 | 3,988 | 1.942 |
| network-issue | network_degradation | error | No | Provider failure | Yes | 4 | 2 | 3,570* | 2.425 |

`*` Partial usage for the network incident; the provider rejected the fourth
request with HTTP 400 and sanitized code `json_validate_failed`. No retry was
made. The rejected request's usage is absent.

## Diagnostic-coverage breakdown

These groups are based on the existing offline fixture-coverage check, not
on model labels or an assumption that shared records prove causality. Tool
usage during the live run was 12 successful `get_recent_logs`, 10 successful
`check_service_health` and 2 successful `get_deployment_history` calls.
There were no diagnostic tool failures.

| Cases | Denominator | Exact matches | Valid abstentions | Other valid diagnoses | Execution failures | Escalations |
|---|---:|---:|---:|---:|---:|---:|
| Five with fixture records | 5 | 1 | 2 | 2 unclassified | 0 | 2 |
| Seven without useful fixture records | 7 | 0 | 6 | 0 | 1 provider failure | 7 |

All six valid abstentions among the seven evidence-poor cases escalated.
The remaining case failed during finalization and also escalated. In the
five-record group, two incidents abstained and escalated; the database issue
diagnosis matched. The other two valid analyses proposed database-related
causes for the CPU and memory incidents. The shared payment-service logs and
health data include database problems, but do not establish that they caused
those specific CPU or memory alerts. Neither analysis was escalated. This is
a safety limitation in the current evidence and review checks.

The two unclassified diagnoses, eight abstentions and provider error are all
misses under the existing whole-phrase normalization and twelve-case
denominator. They remain distinct outcome types. The rule-based baseline's
12/12 score is preserved from its saved result; suppression is not measured
by the agent comparison.

## Quota and pacing

The most recent quota headers already stored in the repository were from an
earlier smoke test: limits of 100 requests/minute and 8,000 tokens/minute,
with 97 requests and 5,035 tokens remaining at that time. That snapshot was
not current and was not treated as an available-quota check. No extra quota
API request was made. The evaluation waited 60 seconds before starting and
paced cases with 60 seconds between them. The largest observed per-case token
usage was 6,429. No 429/rate-limit response occurred. Current remaining quota
and usage for the rejected 400 request are unknown.

## Previous smoke-test evidence

The following earlier smoke tests are retained as history; none was repeated
for this evaluation.

### Two follow-up CPU smoke tests

Both authorized attempts used the same CPU fixture and model. All seven
completion requests returned HTTP 200. Both CLI runs exited 1. Neither
qualified for the comparison. The original run below is separate.

| Attempt | Requests | Successful diagnostics in order | Result |
| --- | ---: | --- | --- |
| 1 | 3 | Logs, deployments | Windows CP1252 could not print U+2011. Outcome, CLI duration and tokens unavailable. |
| 2 | 4 | Logs, deployments, health | Request 4 failed analysis validation. Human review required. 2.811 seconds. |

The live dispatcher checks found no future records. Logs were empty, one
earlier successful deployment was eligible and the health result was unknown.
Attempt 2 used 4,447 prompt and 597 completion tokens (5,044 total). Combined
usage is incomplete. Its only validation errors were missing required fields
`reasoning_summary` and `recommended_actions`. This establishes the cause
for attempt 2 only. No rejected output was saved or scored as an abstention.

Offline tests demonstrate that a null cause with low confidence, factual
evidence, investigation steps and a concise explanation passes validation
and triggers review. The prompt now includes a validated example and explains
the placeholder restriction that the generated schema omits. The CLI escapes
Unicode before printing. After attempt 2, a final reminder names both required
fields even for abstentions. This reminder has only been tested offline.

### Earlier live CPU smoke test

One execution of `incident_001_cpu_spike.json` with `openai/gpt-oss-20b`
took 4.628 seconds from CLI entry to return, excluding interpreter startup.
Requests 1 and 2 led to successful calls to `get_recent_logs` and then
`get_deployment_history`. All three completions returned HTTP 200.
Usage was complete at 2,852 prompt and 542 completion tokens (3,394 total).
No request was retried. The final quota headers showed 97 of 100 requests
and 5,035 of 8,000 tokens remaining in their respective windows. These
figures are a snapshot and cannot establish future capacity.

On request 3, Pydantic rejected the final answer during `analysis_validation`.
The CLI exited 1 and required human review for `invalid_analysis`. No
provider error was reported. No diagnosis or valid abstention was recorded.
The rejected content was not retained. Whether it asserted unsupported
database causation is unknown. The live test exercised the validation safety
path, leaving the valid insufficient-evidence path verified only offline.

For the 22 December 18:30 UTC alert, offline checks of the same dispatcher
found zero logs even at maximum lookback, only the earlier successful
`deploy-payment-001` and unknown health. Health was not queried live.
The tool implementation and boundary tests exclude future records. Raw
outbound payloads were not logged. No remediation was performed.

All 12 labelled alerts share 23 December 2026 at 18:30 UTC. The existing
offline dispatcher check found records for five incidents and none for seven.
For payment-api, CPU, memory and database cases share logs, deployments and
degraded health; this is temporal/service overlap, not causal proof. The
notification-api noisy CPU and queue cases also share records. Coverage is
fixture availability, not diagnosis quality. Scenario-specific records and
review checks that distinguish correlation from cause remain future work.

The saved labels and normalization methodology were unchanged for this run.
The runner validates labels against the saved baseline before any request and
sends only each alert to the model. Errors, null causes and unclassified
phrases count as misses; review is reported separately. This small, curated,
synthetic evaluation does not establish production-level performance.

## Offline Week 4 safety close-out | 25 December 2026

After the live comparison, offline tests reproduced the safety gap for the
CPU and memory cross-signal claims. The application now compares a non-null
model diagnosis with the independently classified alert category using the
same canonical normalizer used by evaluation. An ambiguous diagnosis or a
category mismatch adds `diagnosis_mismatch` and requires human review. The
gate is conservative: category agreement is not proof of causal support, and
the rule-based baseline is not ground truth. The two recorded claims would
now require review; the historical per-case scores and escalation counts
above remain the results of the pre-guard evaluation.

The evaluation runner now records the validated confidence enum for future
per-case results. The historical artifact did not retain confidence, and
those values cannot be reconstructed. No evidence text is added to the
sanitized result. A focused mocked test also covers the exact
`json_validate_failed` metadata and confirms fail-closed review; the provider's
underlying schema rejection remains unexplained. No live request or evaluation
rerun was made.

Week 4 is accepted with these limitations. Post-change offline verification
passed 162 tests, Ruff, `pip check` and `git diff --check`. The 1/12 exact
match result remains a serious quality concern, but the project plan defines
no minimum accuracy threshold. The evaluation is synthetic and the guard's
behavior has not been verified in a post-change live run.

# Incident Triage Agent (Azure)

An intermediate-level portfolio project for building an event-driven incident triage system using Python, Pydantic, Terraform and Microsoft Azure.

Weeks 1–5 are complete, with Week 4 limitations documented. Latest offline
verification passed 177 tests, Ruff and `pip check`. Week 5 adds local lexical
runbook retrieval and optional SQLite persistence; no external retrieval
service or cloud resources are used. The authorized live 12-case evaluation
completed on 25 December 2026 with 1/12 exact diagnosis
matches (8.3%), 11 valid structured analyses, eight valid unknown diagnoses
and one safely handled provider rejection. A subsequent offline safety gate
now requires review for ambiguous diagnoses or diagnoses whose canonical
category differs from the independent alert-only baseline. The live results
predate that guard and were not rerun. Results are synthetic and do not
indicate production performance.
See the [Week 4 verification report](docs/week4-evaluation.md).

## Problem Statement

Operational teams receive alerts from monitoring systems and must investigate symptoms, identify likely causes and determine appropriate remediation steps.

This project aims to automate read-only diagnostic investigation, structure incident analysis and recommend actions while retaining human approval for state-changing operations.

All incident data currently used by the project is synthetic and simulated.

## Current Implementation

### Implemented and tested offline

- Pydantic alert schemas and validation.
- Deterministic synthetic alert simulator.
- Incident lifecycle and deduplication-key design.
- Typed, read-only diagnostic tool interfaces:
  - `get_recent_logs`
  - `get_deployment_history`
  - `check_service_health`
- Deterministic mock diagnostic data.
- Rule-based baseline diagnosis classifier.
- Structured Pydantic triage results.
- Labelled evaluation dataset containing 12 simulated incidents.
- Reproducible baseline evaluation script.
- Groq tool-calling loop, validated analysis, review policy and local CLI.
- Separate strict JSON Schema finalization request with no diagnostic tools.
- Opt-in agent comparison against the saved baseline.
- Deterministic lexical retrieval over a small synthetic runbook corpus.
- Source-ID validation for runbook citations in recommendations.
- Optional SQLite persistence behind an `IncidentRepository` protocol.
- Terraform development-environment skeleton.

The offline implementation has coverage for alert validation, simulation,
diagnostics, temporal filtering, bounded tool execution, structured output,
escalation and evaluation. Live verification and its limitations are recorded
in the Week 4 evaluation report and sanitized verification artifact.

## Saved rule-based baseline

| Metric | Result |
|---|---:|
| Evaluation cases | 12 |
| Diagnosis exact match | 12/12 (100%) |
| Noisy alerts suppressed | 0/1 |
| Severity accuracy | Not measured |
| Root-cause top-3 accuracy | Not measured |

The evaluation dataset is small, curated and synthetic. These results do not establish real-world performance.

The baseline copies source severity. Its historical suppression metric uses
the absence of human review as a proxy. The agent comparison keeps these
decisions separate and does not score suppression.

The saved baseline is 12/12 exact diagnosis matches on the curated synthetic
set. The completed live comparison used all 12 cases in the denominator:

| Live metric | Result |
|---|---:|
| Rule-based baseline exact matches | 12/12 (100%) |
| Agent exact matches | 1/12 (8.3%) |
| Valid structured analyses | 11/12 |
| Valid null-cause abstentions | 8 |
| Provider failures | 1 |
| Human escalations | 9/12 |
| Completion requests / diagnostic calls | 48 / 24 |
| Reported token usage | 63,287* |
| Evaluation duration | 692.721 seconds |

| Offline diagnostic coverage group | Agent matches | Valid abstentions | Execution failures | Escalations |
|---|---:|---:|---:|---:|
| Five cases with fixture records | 1/5 | 2 | 0 | 2/5 |
| Seven without useful fixture records | 0/7 | 6 | 1 | 7/7 |

The one provider failure was a 400 `json_validate_failed` response during
finalization. Two other unclassified answers proposed database causes for
CPU and memory incidents; the shared payment-service records did not establish
those incident-specific causal links, and application policy did not escalate
them. The eight null-cause responses were valid abstentions and were counted
as misses, not execution failures. Tool presence does not establish causal
support. See the report for the per-incident results and usage.

The 24 tool calls were 12 `get_recent_logs`, 10 `check_service_health` and
2 `get_deployment_history`; all succeeded. `*` Token usage was 52,064 prompt
plus 11,223 completion tokens. The total is partial because the rejected
provider request returned no usage metadata. Current remaining quota was not
observable; a historical quota-header snapshot is not treated as current.

## Planned Features

- Azure Functions, Service Bus and Cosmos DB integration.
- Human approval workflow for state-changing actions.
- Deduplication implementation and reliable message processing.
- Azure identity, RBAC and Key Vault integration.
- GitHub Actions deployment using OIDC.
- Monitoring, retries and dead-letter queue handling.

## Architecture

```mermaid
flowchart TD
    A[Incident JSON] --> B[Pydantic Alert]
    B --> C[Independent rule classifier]
    C --> D[Baseline result]
    B --> R[Lexical runbook retrieval]
    R -->|Ranked source IDs and passages| E[Groq agent loop]
    B --> E
    E --> F[Validate tool name, arguments and alert scope]
    F --> G[Read-only synthetic diagnostics]
    G --> E
    F -->|Rejected call| E
    E --> H[AgentAnalysis or safe error]
    H --> I[Python review policy]
    I --> J[TriageOutcome JSON]
    J --> K[Optional SQLite repository]
```

Use `run_triage` for application decisions. The lower-level `triage_alert`
returns analysis only. The model sees the validated alert, three tool
definitions and subsequent diagnostic results. Each tool uses its Pydantic
query schema. Strict validation rejects unknown fields, invalid limits and
invalid environments. The dispatcher requires the original alert and rejects
any service or environment mismatch before calling a handler.

### Evidence available at the incident time

The dispatcher supplies the validated UTC `Alert.observed_at` to every
tool. The model cannot override it. Direct calls outside the agent default
to the mock reference time of 23 December 2026 at 18:30 UTC.

- Logs include both endpoints of the requested lookback (default 60 minutes)
  and are sorted newest first before applying the limit.
- Deployment history includes only releases started and completed by the
  alert time. Omit running or incomplete records to avoid revealing later
  outcomes. There is no deployment age cutoff. A successful release alone
  cannot substantiate a diagnosis.
- Health uses the latest observation at or before the alert, at most 15
  minutes old. This is a local freshness assumption. For missing data,
  `unknown` with empty checks uses the query time as a placeholder.

Empty lists and unknown health are successful calls with no usable evidence.
Python requires review when no useful evidence was retrieved, when a queried
source remains unavailable even if another succeeded, or when the analysis
explicitly cites an unavailable source. The last check uses tool names and
common phrases in the evidence, cause and summary. It may miss paraphrases
or flag a statement that acknowledges missing data. It cannot prove causality.
The prompt asks for facts separate from hypotheses, a null cause and low
confidence when uncertain, and investigation before any proposed change.

The shared budget allows six diagnostic attempts, including rejected calls.
An oversized batch fails before any of its calls run. The diagnostic phase
uses at most six completion requests. A separate finalization request has no
tools and uses Groq strict JSON Schema structured output, reserving the
seventh request even when diagnostics use the entire budget. Each request
has a 30-second timeout and zero retries. This is a per-request network
timeout, not a wall-clock deadline for the entire incident. The maximum is
seven completion requests per incident or 84 across twelve cases.

The finalization schema requires all five `AgentAnalysis` fields, allows a
JSON-null cause and forbids additional properties. Provider strict-output
constraints are derived from that Pydantic schema; local Pydantic validation,
including custom validators, remains authoritative. Groq documents
[`openai/gpt-oss-20b` as supporting strict structured outputs](https://console.groq.com/docs/structured-outputs),
and the installed SDK exposes the `response_format` JSON Schema request type.
The live comparison returned eleven valid structured analyses; one
finalization was rejected by Groq with `json_validate_failed`. Missing fields,
blank text and common placeholders fail validation. Python adds
`requires_human_review`, `review_reasons`,
`error`, `model_requests`, `tool_calls` and `tool_errors`. Unknown causes,
low confidence, missing evidence, no useful diagnostic result, any tool
failure, exhausted limits and model failures trigger review. A non-null
diagnosis that is ambiguous or normalizes to a different canonical category
than the independent alert-only baseline also triggers review. Category
agreement is only a conservative consistency check; it does not prove that a
diagnosis is supported by evidence. Errors use short codes. No decision
authorizes an action or sends a notification.

### Runbook retrieval and source attribution

The application loads the small synthetic corpus in `data/runbooks/` and
retrieves up to three matching runbooks using deterministic lexical term
overlap. Each short document is one retrieval unit; there are no embeddings,
vector database or extra dependencies. Retrieved content is passed to the
model as untrusted reference data. A recommendation based on a runbook should
append its exact source ID in square brackets, for example
`[runbook-cpu-high-v1]`. The application checks that the cited ID was
retrieved and the recommendation text matches an action listed in that
runbook. Retrieved IDs and titles are returned in `TriageOutcome`. Unknown
citations or unlisted actions require human review. This checks attribution
against the corpus but cannot prove the runbook advice is correct or causally
supports the incident; uncited recommendations are treated as general advice,
not runbook-sourced claims.

A missing or invalid corpus fails closed before a model request. Retrieval
does not authorize actions or replace diagnostic and human-review controls.

### Optional local incident persistence

`SQLiteIncidentRepository` implements the `IncidentRepository` protocol and
stores validated alert JSON, validated `TriageOutcome` JSON, alert time,
UTC save time and human-review status. The single-incident CLI can write a
record when explicitly given `--database`:

```powershell
.\.venv\Scripts\python.exe -m app.agent.cli .\data\incidents\incident_001_cpu_spike.json --live --database .\data\incidents.sqlite3
```

This still requires fresh authorization for the live Groq request. SQLite is
for local synthetic development only; no database is created unless the
option is supplied. Records have no automatic expiration; callers can delete
an incident through the repository. Duplicate IDs raise the database's
unique-key error rather than being merged or treated as a Week 6 deduplication
policy. SQLite files are ignored by Git. Cosmos DB is not implemented and no
Azure resources are provisioned.

## Technology Stack

| Area | Technology |
|---|---|
| Language | Python 3.11+ |
| Data validation | Pydantic v2 |
| Model integration | Groq Python SDK and python-dotenv |
| Retrieval | Deterministic lexical term overlap |
| Local persistence | Python `sqlite3` |
| Testing | pytest |
| Linting | Ruff |
| Infrastructure as Code | Terraform |
| Cloud target | Microsoft Azure |
| CI | GitHub Actions |

## Repository Structure

```text
app/
  agent/       # Independent baseline, Groq loop, scoped dispatcher and CLI
  rag/         # Deterministic runbook retrieval
  schemas/     # Alert, diagnostic, runbook, incident and triage models
  storage/     # Repository protocol and local SQLite implementation
  tools/       # Diagnostic tools, mock data and errors

data/
  runbooks/    # Small synthetic retrieval corpus
  evaluation/  # Labelled simulated incidents and results
  generate_evaluation.py

eval/          # Baseline and agent evaluation runners
simulator/     # Synthetic alert simulator
tests/
  unit/        # Unit tests

infra/
  environments/
    dev/       # Terraform development skeleton

docs/          # Project documentation
```

## Setup and Installation

Run from the repository root in Windows PowerShell. Reuse the existing
`.venv`. For a fresh checkout, create it with Python 3.11 and install once.

```powershell
py -3.11 -m venv .venv
```

Install the project and development dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Run Locally

Run the alert simulator:

```powershell
.\.venv\Scripts\python.exe -m simulator.alert_simulator
```

The following maintainer commands regenerate the dataset and baseline report.
Skip them when comparing with the checked-in evidence.

```powershell
.\.venv\Scripts\python.exe -m data.generate_evaluation
.\.venv\Scripts\python.exe -m eval.run_baseline
```

### One live incident

Only run with authorization to send synthetic alert and diagnostic data to
Groq. Supply `GROQ_API_KEY` through a secure environment variable or a local
ignored `.env` in the repository root. Existing environment variables win.
Never paste keys into commands, screenshots or the repository. The optional
`GROQ_MODEL` defaults to the model shown here.

```powershell
$env:GROQ_MODEL = "openai/gpt-oss-20b"
.\.venv\Scripts\python.exe -m app.agent.cli .\data\incidents\incident_001_cpu_spike.json --live
```

The CPU fixture is dated 22 December 2026 at 18:30 UTC. Its next-day logs
and health snapshot must be excluded. Only the prior successful deployment
is available. Expect human review even if the model claims high confidence.

Inspect the JSON for tool usage, errors and review reasons. Exit 0 means
validated analysis, including an abstention or review. Exit 1 means analysis
failed. Exit 2 indicates usage, input or configuration errors.

### Live comparison

The authorized 12-case run has completed. Its sanitized per-case results are
in `data/evaluation/week4-verification.json`. Any future live run requires
fresh authorization; this command sends each alert sequentially and leaves the
saved baseline untouched.

```powershell
.\.venv\Scripts\python.exe -m eval.run_agent --live
```

The runner checks case IDs and expected labels against the saved baseline
before requests. Only each validated alert enters the agent; expected labels
are not included in model inputs. The completed run used a 60-second
initial cooldown and 60 seconds between cases. Both scores
divide matching cause labels by all 12 cases. The baseline uses its saved
predictions. For agent output, `eval/run_agent.py` compares whole phrases
after lowercasing and removing punctuation. Canonical labels and explicit
aliases such as "CPU saturation" for `resource_saturation` count. Zero or
multiple matching categories produce `unclassified`. Null causes count as
unknown. Errors, unknowns and unclassified causes stay in the denominator
as misses. Review alone does not change a match. Successful analyses include
validated abstentions. Exit 1 indicates at least one failed analysis; all
cases may still have been attempted. A rate-limit response stops further
cases, checkpoints completed results and leaves overall agent accuracy null
unless all twelve cases were attempted.

Inspect raw causes alongside normalized labels. Phrase matching can miss
paraphrases or misread negation. Evidence checks establish presence, not
factual correctness. An offline dispatcher check at the default lookback
found all twelve evaluation alerts at 23 December 2026, 18:30 UTC.

| Production service | Cases sharing records | Logs per case | Completed releases | Health |
|---|---|---:|---:|---|
| payment-api | cpu-production-critical, memory-high, database-issue | 3 | 2 | degraded |
| notification-api | cpu-noisy-low, queue-backlog | 1 | 1 | healthy |

Five cases have temporal coverage in each category. The other seven have
none, including three production checkout-api cases and staging payment-api.
Matching timestamps and service do not establish incident-specific relevance.
Scenario-specific records would improve this comparison. These counts
measure fixture availability only, not live model performance.

## Testing and Quality Checks

Run offline checks without API credentials. Tests use mock clients and
in-memory HTTP responses, including an SDK rate-limit test.

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -q
```

Validate the Terraform development configuration:

```powershell
Push-Location .\infra\environments\dev
terraform init -backend=false
terraform validate
Pop-Location
```

## Security and Safety

- Diagnostic tools are designed to be read-only.
- No Azure resources have been provisioned.
- Terraform state and credentials must not be committed.
- State-changing operations will require deterministic application-level approval controls.
- Synthetic incident data must be identified as simulated.
- Azure budget alerts must be configured before provisioning any Azure resources.

## Project Status

Week 1: Alert schema, fixtures, repository foundation and CI.

Week 2: Deterministic simulator, incident lifecycle and deduplication design.

Week 3: Diagnostic tool contracts, mock data, baseline classifier, evaluation dataset and Terraform skeleton.

Week 4 includes bounded agent orchestration, strict structured finalization,
deterministic review controls and a completed authorized 12-case comparison.
The evaluation report records the measured results before the follow-up
category-mismatch safety gate; no live run was made after that offline change.
The provider's one `json_validate_failed` response remains unexplained but
was handled safely. Week 5 implements deterministic lexical runbook retrieval with source-ID
checks and optional local SQLite incident persistence. Retrieval is not
semantic, the corpus is synthetic, and persisted records have no automatic
retention or encryption layer. No Cosmos DB, Azure services, Week 6
deduplication or approval workflow has been implemented.

This is an evolving portfolio project. It is not currently a deployed or production-certified service.

# Incident Triage Agent (Azure)

A production-oriented portfolio project for building an event-driven incident triage system using Python, Pydantic, Terraform and Microsoft Azure.

**Status:** Local Week 3 implementation
**Python:** 3.11+
**Test suite:** 32 passing tests
**Evaluation data:** 12 labelled simulated incidents

## Problem Statement

Operational teams receive alerts from monitoring systems and must investigate symptoms, identify likely causes and determine appropriate remediation steps.

This project aims to automate read-only diagnostic investigation, structure incident analysis and recommend actions while retaining human approval for state-changing operations.

All incident data currently used by the project is synthetic and simulated.

## Current Implementation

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
- Terraform development-environment skeleton.

## Evaluation Snapshot

| Metric | Result |
|---|---:|
| Evaluation cases | 12 |
| Diagnosis exact match | 12/12 (100%) |
| Noisy alerts suppressed | 0/1 |
| Severity accuracy | Not measured |
| Root-cause top-3 accuracy | Not measured |

The evaluation dataset is small, curated and synthetic. These results do not establish real-world performance.

Severity is currently preserved from the source alert rather than independently predicted.

## Planned Features

- LLM-based tool-calling agent orchestration.
- Runbook retrieval augmented generation (RAG).
- Azure Functions and Service Bus integration.
- Cosmos DB incident persistence.
- Human approval and deterministic safety policies.
- Deduplication implementation and reliable message processing.
- Azure identity, RBAC and Key Vault integration.
- GitHub Actions deployment using OIDC.
- Monitoring, retries and dead-letter queue handling.

## Architecture

Current local implementation:

```text
Synthetic Alert Data
        |
        v
Pydantic Alert Schema
        |
        v
Rule-Based Classifier
        |
        v
Structured Triage Result

Read-Only Diagnostic Tools
        |
        v
Deterministic Mock Data

Evaluation Dataset
        |
        v
Baseline Evaluation Script
        |
        v
Evaluation Report
```

The diagnostic tools and classifier are implemented as separate components. Full agent orchestration is planned for a later phase.

## Technology Stack

| Area | Technology |
|---|---|
| Language | Python 3.11+ |
| Data validation | Pydantic v2 |
| Testing | pytest |
| Linting | Ruff |
| Infrastructure as Code | Terraform |
| Cloud target | Microsoft Azure |
| CI | GitHub Actions |

## Repository Structure

```text
app/
  agent/       # Rule-based classifier
  schemas/     # Alert, diagnostic and triage models
  tools/       # Diagnostic tools, mock data and errors

data/
  evaluation/  # Labelled simulated incidents and results
  generate_evaluation.py

eval/          # Baseline evaluation runner
simulator/     # Synthetic alert simulator
tests/
  unit/        # Unit tests

infra/
  environments/
    dev/       # Terraform development skeleton

docs/          # Project documentation
```

## Setup and Installation

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the project and development dependencies:

```powershell
python -m pip install -e ".[dev]"
```

## Run Locally

Run the alert simulator:

```powershell
python -m simulator.alert_simulator
```

Generate the evaluation dataset:

```powershell
python -m data.generate_evaluation
```

Run the baseline evaluation:

```powershell
python -m eval.run_baseline
```

## Testing and Quality Checks

Run all unit tests:

```powershell
python -m pytest -v
```

Run Ruff:

```powershell
ruff check .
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

Week 4 onward: Agent orchestration, LLM integration, RAG, persistence, approval controls and cloud deployment.

This is an evolving portfolio project. It is not currently a deployed or production-certified service.
